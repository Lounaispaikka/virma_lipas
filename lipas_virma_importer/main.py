import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import geojson
import pyproj
import shapely.wkb
from geoalchemy2.shape import from_shape
from pyproj import CRS
from shapely.geometry import MultiLineString, shape
from shapely.ops import transform, unary_union
from shapely.prepared import prep
from sqlalchemy import text

from . import config, database, lipas_api
from . import database as db

DEBUG=config.DEBUG
if config.SENTRY_DSN:
    #TODO: BUG: TEST: https://github.com/getsentry/sentry-python/issues/1941#issuecomment-1467873449
    import sentry_sdk
    sentry_sdk.init(config.SENTRY_DSN)

crs = CRS.from_epsg(config.epsg)
crs_geojson = CRS.from_epsg(4326) # CRS84 is equivalent to WGS84 for which the standard EPSG code is EPSG:4326. urn:ogc:def:crs:OGC:1.3:CRS84

fromGeoJSONToOurProjection = pyproj.Transformer.from_crs(crs_geojson, crs, always_xy=True).transform

logging.basicConfig(format='%(asctime)s %(levelname)-8s [%(filename)s:%(lineno)d] %(message)s',
    datefmt='%Y-%m-%d:%H:%M:%S',
    level=logging.INFO)

log = logging.getLogger(__name__)
log.setLevel(DEBUG and logging.DEBUG or logging.INFO)
log.info("Starting lipas")
log.debug("Debug logging enabled")

#TODO: untested, buggy
langs = ["fi"]  #,"sv","en"

sportsPlaceTypes=None

db.connect()
def buildSportsPlaceTypes():

    for lang in langs:
        sportsPlaceTypes={}
        resp = lipas_api.sports_place_types()
        t={}
        with db.ReadySession.begin() as session:
            for entry in resp.json():
                typeCode=entry["typeCode"]
                geometryType = lipas_api.toGeoEnum(entry["geometryType"])
                t[typeCode]={
                    "name": entry["name"],
                    "geometryType": geometryType,
                    #"description": entry["description"],
                    "subCategory": entry["subCategory"],
                }

                lipasType=db.LipasTypes(typeCode=entry["typeCode"],
                                    typeName=entry["name"])#TODO: ,geometryType=geometryType)

                session.merge(lipasType)
        sportsPlaceTypes[lang] = t

        log.info("sportsPlaceTypes count for %s: %d", lang,
                    len(sportsPlaceTypes[lang]))

    return sportsPlaceTypes

def build_stat_classifications_kunta():
    return lipas_api.get_stat_classifications_kunta()

ignored_types = db.get_ignored_lipas_types()
if ignored_types:
    log.info("Import ignoring sport place types: %s",ignored_types)

importModifiedAfter = db.latestModifiedLipas()
if importModifiedAfter:
    # TODO: Maybe excessive safety margin
    importModifiedAfter = importModifiedAfter-timedelta(days=1)
elif DEBUG:
    log.error("EMPTY DATABASE: Requesting at most only 30 days of changed data for testing only!!")
    importModifiedAfter= datetime.now()-timedelta(days=30)

def processPlace(place, lang,session):
    sports_place_id = place["sportsPlaceId"]

    typeCode = place["type"]["typeCode"]
    if ignored_types and typeCode in ignored_types:
        return


    typeinfo = sportsPlaceTypes[lang][typeCode]


    geometryType = typeinfo["geometryType"]
    # Areas are not supported (2023 decision, Lounaistieto)
    if geometryType == db.GeometryType.area:
        return

    # Download additional info from new undocumented API
    sportsPlaceMeta = lipas_api.get_sports_place(place["sportsPlaceId"])
    place.update(sportsPlaceMeta)

    # Drafts are never imported
    status = place.get("status")
    if status == "planning":
        log.info("Skipping draft sports place %s (%s)", sports_place_id, place.get("name"))
        return


    if not place.get("freeUse", True) and config.onlyFreeUse:
        return #TODO: BUG: freeUse flag might be toggled after initial run, won't remove alreayd imported data currently and stops updating it

    # check that undocumented ids match
    assert place["lipas-id"]==sports_place_id

    loc = place["location"]
    geometries = loc["geometries"]
    www = place.get("www")
    name = place["name"]
    comment = place.get("comment")
    length_m = place.get("properties",{}).get("route-length-km")
    if length_m:
        length_m=length_m*1000


    # geojson cannot load tables, we must redump our data
    geomFeature=geojson.loads(json.dumps(geometries))

    assert geomFeature.is_valid,str(geomFeature.errors())


    if geometryType == db.GeometryType.route:
        # merge linestrings to multilinestring
        shaped = MultiLineString([transform(fromGeoJSONToOurProjection, shape(f.geometry)) for f in geomFeature.features])
    else:
        # points: the api may return several features (or something else than a point),
        # the first one is used
        geometry = geomFeature[0]["geometry"]
        shaped = transform(fromGeoJSONToOurProjection, shape(geometry))

    if shaped.has_z:
        #TODO: Store Z
        #From: https://github.com/shapely/shapely/issues/709#issuecomment-816504794
        shaped=shapely.wkb.loads(shapely.wkb.dumps(shaped, output_dimension=2))

    # GeoJSON and PSQL coordinate orders are different

    # sports_place_id=510679
    # POINT (3054753 4041473) AFRICA?? BAD
    # POINT (311176  6698723) ANOTHER EXAMPLE? Straight from Lipas
    # POINT (222780  6734461) EXAMPLE OK
    #geom = ST_FlipCoordinates(ST_GeomFromEWKT(from_shape(shaped)))

    # Make sure we are still what we say we are
    geomType = db.shapelyTypeToDB.get(shaped.geom_type)
    if geomType != geometryType:
        log.warning("Skipping sports place %s (%s): expected %s but the geometry is %s",
                    sports_place_id, name, geometryType, shaped.geom_type)
        return

    geom = from_shape(shaped,config.epsg)

    lastModified = datetime.strptime(place["lastModified"],
                                     config.LIPAS_DATETIME_FORMAT)


    sportsPlace = db.Lipas(sports_place_id=sports_place_id,
                            name_fi=name,
                            www=www,
                            geom=geom,
                            cityCode = place["location"]["city"]["city-code"],
                            geomType=geomType,
                            length_m = length_m,
                            lastModified=lastModified,
                            info_fi = comment,
                            email=place.get("email"),
                            owner=place.get("admin"),
                            telephone=place.get("phone-number"),
                            typeCode=typeCode,
                            status=status)
    session.merge(sportsPlace)

    #TODO: Infer class1,class2 based on previous classes
    #TODO: allow unclassified to be reclassified based on new classifications done by user
    sportsPlaceAnnotation = session.query(db.Annotations).filter(db.Annotations.sports_place_id == sports_place_id).first()
    if not sportsPlaceAnnotation:
        guess = database.guess_annotation_for_type_code(typeCode) or {}
        sportsPlaceAnnotation = db.Annotations(sports_place_id=sports_place_id,class1_fi=guess.get("class1_fi"),class2_fi=guess.get("class2_fi"))
        session.add(sportsPlaceAnnotation)

def processSportPlaces(sportsPlaces):
    # TODO: BUG: we risk skipping lipas entries without full sync, because relying  on lastModified. Use
    # NOTE: Has to be sessioned in language level due to above
    with db.ReadySession() as session:
        lastModifiedMax=None
        for lang in langs:
            for idx,sportsPlace in enumerate(sportsPlaces[lang]):
                processPlace(sportsPlace, lang,session)

                lastModified = sportsPlace["lastModified"]
                lastModifiedMax=max(lastModifiedMax or lastModified,lastModified)

                if idx%100==0:
                    log.debug("Processing: So far processed %d places for language %s",idx+1,lang)
                    session.commit()
            log.debug("Finished processing %d places for language %s",idx+1,lang)
        db.last_import_time(session,lastModifiedMax)
        session.commit()


def run_annotation_guesses():
  with db.ReadySession() as session:
    for res in db.process_unannotated(session):
        new_annotation = db.guess_annotation_for_type_code(res.typeCode)
        if new_annotation and new_annotation.get("class1_fi") and new_annotation.get("class2_fi"):
            log.info("%s wants to be %s",res.name_fi,new_annotation)
            res.annotation.class1_fi = new_annotation["class1_fi"]
            res.annotation.class2_fi = new_annotation["class2_fi"]
    session.commit()

def delete_removed_sport_places():
    latest_delete_query_time = db.latest_delete_query_time()
    deletions = lipas_api.download_deleted_sports_places(latest_delete_query_time)
    latest_delete_query_time=deletions and max(deletions.values()) or latest_delete_query_time
    with db.ReadySession() as session:
        potentially_deleted=db.sports_places_by_id(session,list(deletions.keys())+[])
        for sportsPlace in potentially_deleted:
            deletedAt = deletions[sportsPlace.sports_place_id]
            if deletedAt > sportsPlace.lastModified:
                log.warning("Deleting %s",sportsPlace.sports_place_id)
                session.delete(sportsPlace)
        session.commit()
        db.latest_delete_query_time(latest_delete_query_time)
        session.commit()

def sync_sports_site_statuses():
    """Store the LIPAS status of every imported place, the incremental import may miss status changes.

    A place that has become a draft (planning) is deleted, drafts are never shown.
    """
    statuses = lipas_api.download_sports_site_statuses(config.cityCodes)
    with db.ReadySession() as session:
        changed = 0
        for sportsPlace in session.query(db.Lipas):
            status = statuses.get(sportsPlace.sports_place_id)
            if status is None:
                continue  # outside CITY_CODES or deleted, delete_removed_sport_places() handles deletions
            if status == "planning":
                log.warning("Deleting %s (%s), it is a draft in LIPAS", sportsPlace.sports_place_id, sportsPlace.name_fi)
                session.delete(sportsPlace)
                continue
            if sportsPlace.status != status:
                sportsPlace.status = status
                changed += 1
        session.commit()
        log.info("Updated the status of %d sports places", changed)


def region_polygon():
    """The municipalities of CITY_CODES (2017 boundaries, WGS84). The LOI API has no municipality filter."""
    path = Path(__file__).resolve().parent.parent / "kunta_maakunta_seutukunta.json"
    features = json.loads(path.read_text())["features"]
    polygons = [shape(f["geometry"]) for f in features if int(f["properties"]["k_koodi"]) in config.cityCodes]
    return prep(unary_union(polygons))


def import_lois():
    """Mirror the active point LOIs of the region. Drafts and polygon LOIs are never imported.

    Full sync on every run: the API has no modified-since filter and there are only a few
    thousand LOIs. LOIs that are no longer returned (deleted, or not active any more) are deleted.
    """
    region = region_polygon()
    lois = {}
    for item in lipas_api.download_lois(statuses=("active",)):
        if item["status"] != "active":
            continue
        features = item["geometries"]["features"]
        if len(features) != 1 or features[0]["geometry"]["type"] != "Point":
            continue  # polygon LOIs are not supported
        point = shape(features[0]["geometry"])
        if not region.contains(point):
            continue
        lois[item["id"]] = (item, point)
    log.info("%d active point LOIs in the region", len(lois))
    if not lois:
        log.error("No LOIs returned, refusing to delete all the LOIs")
        return

    with db.ReadySession() as session:
        for loi_id, (item, point) in lois.items():
            shaped = transform(fromGeoJSONToOurProjection, point)
            if shaped.has_z:
                shaped = shapely.wkb.loads(shapely.wkb.dumps(shaped, output_dimension=2))
            images = item.get("images") or []
            session.merge(db.Loi(
                loi_id=loi_id,
                last_modified=lipas_api.parse_v2_datetime(item["event-date"]),
                loi_type=item["loi-type"],
                loi_category=item.get("loi-category"),
                name_fi=(item.get("name") or {}).get("fi"),
                info_fi=(item.get("description") or {}).get("fi"),
                www_picture=images[0].get("url") if images else None,
                status=item["status"],
                geom=from_shape(shaped, config.epsg),
            ))
        session.flush()

        removed = session.query(db.Loi).filter(db.Loi.loi_id.notin_(list(lois))).all()
        for loi in removed:
            log.warning("Deleting LOI %s (%s %s)", loi.loi_id, loi.loi_type, loi.name_fi)
            session.delete(loi)

        annotated = {a.loi_id: a for a in session.query(db.LoiAnnotations)}
        for loi in session.query(db.Loi):
            annotation = annotated.get(loi.loi_id)
            if annotation is None:
                annotation = db.LoiAnnotations(loi_id=loi.loi_id)
                session.add(annotation)
            if not annotation.class1_fi or not annotation.class2_fi:
                guess = db.guess_annotation_for_loi_type(loi.loi_type)
                if guess:
                    annotation.class1_fi = annotation.class1_fi or guess["class1_fi"]
                    annotation.class2_fi = annotation.class2_fi or guess["class2_fi"]
        session.commit()


# Native rows linked to a LIPAS place or LOI that points_combined / routes_combined currently show.
_SHOWN_NATIVES = {
    "points": """
        SELECT gid FROM points p
        WHERE (p.lipas_id > 1 AND p.lipas_id IN (
                  SELECT id FROM points_combined WHERE datasource = 'lipas' AND id IS NOT NULL
                  UNION SELECT id FROM routes_combined WHERE datasource = 'lipas'))
           OR (p.lipas_id = 1 AND p.lipas_loi_id IN (
                  SELECT lipas_loi_id FROM points_combined WHERE datasource = 'lipas' AND lipas_loi_id IS NOT NULL))""",
    "routes": """
        SELECT gid FROM routes r
        WHERE r.lipas_id > 1 AND r.lipas_id IN (
                  SELECT id FROM points_combined WHERE datasource = 'lipas' AND id IS NOT NULL
                  UNION SELECT id FROM routes_combined WHERE datasource = 'lipas')""",
}


def delete_shown_natives():
    """Delete the native Virma rows whose LIPAS copy is shown, so that no place is drawn twice.

    LIPAS is the master: once an admin shows the LIPAS copy (lipas_manage / lipas_loi_manage), the
    Virma row goes, whatever its class, image or location. The rows are copied to
    virma_swap_deleted_points / virma_swap_deleted_routes first. Behind the DELETE_SHOWN_NATIVES flag.
    """
    with db.ReadySession() as session:
        for table, query in _SHOWN_NATIVES.items():
            gids = [row[0] for row in session.execute(text(query))]
            if not gids:
                continue
            session.execute(text(f"INSERT INTO virma_swap_deleted_{table} SELECT * FROM {table} WHERE gid = ANY(:gids)"), {"gids": gids})
            session.execute(text(f"DELETE FROM {table} WHERE gid = ANY(:gids)"), {"gids": gids})
            log.warning("Deleted %d native %s shown from LIPAS: gid %s", len(gids), table, ", ".join(map(str, gids)))
        session.commit()


def main():
    #print("download_deleted_sports_places",len(lipas_api.download_deleted_sports_places()))

    log.info("Running delete_removed_sport_places()")
    delete_removed_sport_places()

    global sportsPlaceTypes
    log.info("Running buildSportsPlaceTypes()")
    sportsPlaceTypes = buildSportsPlaceTypes()
    log.info("Running build_stat_classifications_kunta()")
    build_stat_classifications_kunta()
    log.info("Running downloadSportsPlacesUpdates(%s,after %s)",langs,importModifiedAfter)
    sportsPlaces = lipas_api.downloadSportsPlacesUpdates(langs,importModifiedAfter=None if config.FULL_UPDATE else importModifiedAfter)

    log.info("Running processSportPlaces()")
    processSportPlaces(sportsPlaces)

    log.info("Running run_annotation_guesses()")
    run_annotation_guesses()

    log.info("Running sync_sports_site_statuses()")
    sync_sports_site_statuses()

    log.info("Running import_lois()")
    import_lois()

    if config.DELETE_SHOWN_NATIVES:
        log.info("Running delete_shown_natives()")
        delete_shown_natives()

    log.info("Finished")

#main()
#sppi=downloadSportsPlaceIDs()
#print(sppi)
