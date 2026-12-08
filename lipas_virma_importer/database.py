import enum
import logging
from datetime import datetime
from functools import lru_cache

import sqlalchemy
import sqlalchemy.orm.session
from geoalchemy2 import Geometry
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Sequence,
    String,
    UniqueConstraint,
    create_engine,
    func,
    or_,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import contains_eager, declarative_base, relationship, sessionmaker

from . import config

log = logging.getLogger(__name__)

# select class1_fi,class2_fi from lipas where typeCode=?
# select most frequent class1_fi,class2_fi combo

Base = declarative_base()

class GeometryType(enum.Enum):
    point = 0
    route = 1
    area = 2

# DESIGN: https://gis.stackexchange.com/a/11506
# DESIGN: https://stackoverflow.com/a/4813817
class Lipas(Base):

    __tablename__ = 'lipas'

    sports_place_id = Column('sports_place_id', Integer, primary_key=True, autoincrement=False, comment="lipas id")
    lastModified = Column('last_modified',DateTime, unique=False, server_default=func.now(), nullable=False,comment="Automatically updated last modified date from lipas")

    typeCode = Column('type_code',Integer, ForeignKey("lipas_types.type_code"), unique=False, nullable=False,comment="lipas category")
    cityCode = Column('city_code',Integer, unique=False, nullable=True,comment="cityCode")

    name_fi = Column(String, unique=False, nullable=False,comment="name of place")
    info_fi = Column(String, unique=False, nullable=True,comment="lipas comment")
    www = Column(String, unique=False, nullable=True,comment="webpage")
    geom = Column(Geometry(srid=config.epsg, spatial_index=False), unique=False, nullable=False,comment="geometry, can be point or (m)linestring/route or possibly an area")
    geomType = Column('geom_type',Enum(GeometryType), unique=False, nullable=False,comment="geom column type (possibly redundant)")

    #class1_fi = Column(String, unique=False, nullable=True,comment="virma class1")
    #class2_fi = Column(String, unique=False, nullable=True,comment="virma class2")

    #muncipali = Column(String, unique=False, nullable=True,comment="virma style muncipality | lipas:postalOffice")
    #subregion = Column(String, unique=False, nullable=True,comment="virma style subgregion | lipas:neighborhood")

    email = Column(String, unique=False, nullable=True,comment="email")

    owner = Column(String, unique=False, nullable=True,comment="owner")
    telephone = Column(String, unique=False, nullable=True,comment="tel")
    #www_picture = Column(String, unique=False, nullable=True,comment="URL to image")
    length_m = Column(Integer, unique=False, nullable=True,comment="autocalculated length if route")
    status = Column(String, unique=False, nullable=True,
                    comment="LIPAS status: active, out-of-service-temporarily, out-of-service-permanently, "
                            "incorrect-data. planning (drafts) is never imported. NULL = not synced yet")

    # The gid is unique across all the tables of the virma application, the
    # sequence starts high enough for the other projects of the database. The
    # sequence is created by the alembic migrations, it is not owned by the
    # column, so the other projects can use it as well.
    gid = Column('gid', Integer, server_default=text("nextval('virma_gid_generator')"), unique=False, nullable=False,
                 comment="virma gid for uniqueness across all tables")

    annotation = relationship("Annotations", cascade="all,delete", uselist=False, backref="lipas")

    __table_args__ = (
        Index('idx_lipas_geom', 'geom', postgresql_using='gist'),
        Index('lipas_geom_type_idx', 'geom_type'),
        Index('lipas_gid_idx', 'gid', unique=True),
    )

    def __repr__(self):
        return f"<LipasMirrorDB (id={self.sports_place_id!r}, name={self.name_fi!r})>"

shapelyTypeToDB={
  "Point": GeometryType.point,
  "MultiPoint": GeometryType.point,

  "LineString": GeometryType.route,
  "MultiLineString": GeometryType.route,

  "Polygon": GeometryType.area,
  "MultiPolygon": GeometryType.area,
}

class VirmaClass1(Base):

    __tablename__ = 'class1'

    id = Column('id',Integer, Sequence('class1_id_seq'), unique=False, nullable=False)
    class1_fi = Column('class1_fi',String, primary_key=True, unique=False, nullable=False)
    class1_se = Column('class1_se',String, unique=False, nullable=False)
    class1_en = Column('class1_en',String, unique=False, nullable=False)

    __table_args__ = (
        UniqueConstraint('class1_se', 'class1_en', 'class1_fi', name='class1_un'),
    )

    def __repr__(self):
        return f"<VirmaClass1 (id={self.id!r}, name={self.class1_fi!r})>"

class VirmaClass2(Base):

    __tablename__ = 'class2'

    id = Column('id',Integer, Sequence('class2_id_seq'), unique=False, nullable=False)
    class2_fi = Column('class2_fi',String, primary_key=True, unique=False, nullable=False)
    class2_se = Column('class2_se',String, unique=False, nullable=False)
    class2_en = Column('class2_en',String, unique=False, nullable=False)

    __table_args__ = (
        UniqueConstraint('class2_se', 'class2_en', 'class2_fi', name='class2_un'),
    )

    def __repr__(self):
        return f"<VirmaClass2 (id={self.id!r}, name={self.class2_fi!r})>"

class LipasTypes(Base):

    __tablename__ = 'lipas_types'

    typeCode = Column('type_code',Integer, primary_key=True,comment="typeCode")
    typeName = Column('type_name',String, unique=False, nullable=False,comment="typeName")
    typeName_se = Column('type_name_se',String, unique=False, nullable=True,comment="typeName se")
    typeName_en = Column('type_name_en',String, unique=False, nullable=True,comment="typeName en")
    import_enabled = Column('import',Boolean, unique=False, nullable=False, default=True, server_default=text("true"), comment="import this type")
    #TODO:
    # geometry_type = Column('geometry_type',Enum(GeometryType), unique=False, nullable=False,comment="geom column type")

    def __repr__(self):
        return f"<LipasType (id={self.typeCode!r}, name={self.typeName!r}, import={self.import_enabled!r})>"

class LipasConfig(Base):

    __tablename__ = 'lipas_config'

    key = Column('key',String, primary_key=True,comment="key")
    val_str = Column('str',String, unique=False, nullable=True,comment="str val")
    val_num = Column('num',Integer, unique=False, nullable=True,comment="num val")
    val_date = Column('date',DateTime, unique=False, nullable=True,comment="dateval")

    def __repr__(self):
        return f"<LipasConfig (key={self.key!r})>"

class Annotations(Base):
    __tablename__ = "lipas_annotations"
    sports_place_id = Column(Integer, ForeignKey("lipas.sports_place_id"), nullable=False, primary_key=True)
    sports_place = relationship('Lipas', backref='lipas_annotations', uselist=False, viewonly=True)

    class1_fi   = Column(String, ForeignKey("class1.class1_fi"), unique=False,  nullable=True,comment="virma class1")
    class2_fi   = Column(String, ForeignKey("class2.class2_fi"), unique=False,  nullable=True,comment="virma class2")
    www_picture = Column(String, unique=False, nullable=True,comment="show a picture")
    admin_notes = Column(String, unique=False, nullable=True)
    hidden      = Column(Boolean, unique=False, nullable=True, comment='Really hides the Lipas place: true or NULL (not reviewed by the admin yet) = not shown in Virma, false = shown (if class1_fi is set). Different from points.hidden/routes.hidden, which mean "pois käytöstä" (shown greyed out).')

    __table_args__ = (
        Index('lipas_annotations_class1_fi_idx', 'class1_fi'),
        Index('lipas_annotations_sports_place_id_idx', 'sports_place_id'),
    )

    def __repr__(self):
        return f"<Annotation (id={self.sports_place_id!r}, class2_fi={self.class2_fi!r})>"



class Loi(Base):
    """LIPAS locations of interest (LOI), points only. Polygon LOIs are not imported."""

    __tablename__ = 'lipas_loi'

    loi_id = Column(UUID(as_uuid=False), primary_key=True, comment="LIPAS LOI id")
    last_modified = Column(DateTime, nullable=False, comment="event-date from LIPAS")
    loi_type = Column(String, nullable=False, comment="LIPAS loi-type, e.g. parking-spot")
    loi_category = Column(String, nullable=True, comment="LIPAS loi-category")
    name_fi = Column(String, nullable=True, comment="name, many LOIs have none")
    info_fi = Column(String, nullable=True, comment="LIPAS description")
    www_picture = Column(String, nullable=True, comment="first image of the LOI in LIPAS")
    status = Column(String, nullable=False, comment="LIPAS status, only active LOIs are imported")
    geom = Column(Geometry('POINT', srid=config.epsg, spatial_index=False), nullable=False, comment="point geometry")
    gid = Column('gid', Integer, server_default=text("nextval('virma_gid_generator')"), nullable=False,
                 comment="virma gid for uniqueness across all tables")

    annotation = relationship("LoiAnnotations", cascade="all,delete", uselist=False, backref="loi")

    __table_args__ = (
        Index('idx_lipas_loi_geom', 'geom', postgresql_using='gist'),
        Index('lipas_loi_gid_idx', 'gid', unique=True),
        Index('lipas_loi_type_idx', 'loi_type'),
        {'comment': 'LIPAS locations of interest (LOI), points only. Polygon LOIs are not imported.'},
    )

    def __repr__(self):
        return f"<Loi (id={self.loi_id!r}, type={self.loi_type!r}, name={self.name_fi!r})>"


class LoiAnnotations(Base):
    __tablename__ = "lipas_loi_annotations"
    loi_id = Column(UUID(as_uuid=False), ForeignKey("lipas_loi.loi_id", ondelete="CASCADE"), primary_key=True)

    class1_fi = Column(String, ForeignKey("class1.class1_fi"), nullable=True, comment="virma class1")
    class2_fi = Column(String, ForeignKey("class2.class2_fi"), nullable=True, comment="virma class2")
    admin_notes = Column(String, nullable=True)
    hidden = Column(Boolean, nullable=True, comment='Same as lipas_annotations.hidden: true or NULL (not reviewed by '
                    'the admin yet) = not shown in Virma, false = shown (if class1_fi is set).')

    def __repr__(self):
        return f"<LoiAnnotation (id={self.loi_id!r}, class2_fi={self.class2_fi!r})>"


# Class guesses for LOIs: the classes already given to LOIs of the same type, and
# the classes of the Virma points that were matched to a LOI of that type
# (points.lipas_id = 1, points.lipas_loi_type). Only classes that exist are used.
statement_get_loi_annotation_scores = text("""
    select loi_type, sum(score) as score, class1_fi, class2_fi from (
        select l.loi_type, count(*) as score, a.class1_fi, a.class2_fi
        from lipas_loi_annotations a join lipas_loi l on l.loi_id = a.loi_id
        where a.class2_fi is not null
        group by 1, 3, 4
        union all
        select p.lipas_loi_type, count(*), p.class1_fi, p.class2_fi
        from points p
        where p.lipas_id = 1 and p.lipas_loi_type is not null and p.class2_fi is not null
        group by 1, 3, 4
    ) s
    where class1_fi in (select class1_fi from class1) and class2_fi in (select class2_fi from class2)
    group by loi_type, class1_fi, class2_fi
""")

@lru_cache(maxsize=2)
def get_loi_annotation_scores():
    scorings = {}
    with ReadySession() as session:
        for row in session.execute(statement_get_loi_annotation_scores):
            scorings.setdefault(row.loi_type, []).append(
                {"score": row.score, "class1_fi": row.class1_fi, "class2_fi": row.class2_fi})
    for scorelist in scorings.values():
        scorelist.sort(key=lambda d: d["score"], reverse=True)
    return scorings

def guess_annotation_for_loi_type(loi_type):
    scores = get_loi_annotation_scores().get(loi_type)
    return scores[0] if scores else None


# Returns scores from placeid to virma class1,class2 based on previous classes and uses those for missing annotations

statement_get_annotation_scores = text("""
    select
        type_code,
        COUNT(*) as score,
        class1_fi,
        class2_fi

    from
        lipas_annotations
    left join lipas
        on lipas.sports_place_id = lipas_annotations.sports_place_id
    where lipas_annotations.class2_fi is not null
    group by
        class1_fi,
        class2_fi,
        type_code
""")

@lru_cache(maxsize=2)
def get_ignored_lipas_types():
    with ReadySession() as session:
        q=session.query(LipasTypes.import_enabled,LipasTypes.typeCode).filter(LipasTypes.import_enabled.is_(False))
        return [row[1] for row in q.all()]

@lru_cache(maxsize=2)
def get_annotation_scores():
    scorings={}
    with ReadySession() as session:
        #q = session.query(Annotations.class1_fi,Annotations.class2_fi,Lipas.typeCode).select_from(Lipas).join(Lipas.annotation).distinct().filter(Annotations.class2_fi != '')
        for row in session.execute(statement_get_annotation_scores):
            scorelist=scorings.get(row.type_code,[])
            scorings[row.type_code]=scorelist
            scorelist.append(

                {
                    "score": row.score,
                    "class1_fi": row.class1_fi,
                    "class2_fi": row.class2_fi,
                }
             )
    for scorelist in scorings.values():
        scorelist.sort(key=lambda d: ((d.get("class1_fi") and d.get("class2_fi")) and 1 or 0,d['score']), reverse=True)
    return scorings

def guess_annotation_for_type_code(typeCode):
    retlist = get_annotation_scores().get(typeCode)
    if not retlist:
        return
    for ret in retlist:
        if ret.get("class1_fi") and ret.get("class2_fi"):
            return ret
    for ret in retlist:
        if ret.get("class1_fi"):
            return ret
    for ret in retlist:
        if ret.get("class2_fi"):
            return ret

def process_unannotated(session):
    # https://docs.sqlalchemy.org/en/20/orm/queryguide/relationships.html#using-contains-eager-to-load-a-custom-filtered-collection-result
    return  (
                session.query(Lipas)
                    .join(Lipas.annotation)
                    .filter(or_(Annotations.class2_fi.is_(None),Annotations.class1_fi.is_(None)))
                    .options(contains_eager(Lipas.annotation))
                    .execution_options(populate_existing=True)
            )



def latestModifiedLipas():
    with ReadySession() as session:
        return last_import_time(session)

def latest_delete_query_time(set_latest=None):
    with ReadySession() as session:
        last_deletion_query = session.query(LipasConfig).filter_by(key = 'last_deletion_query').first()

        if set_latest:
            log.info("Setting last_deletion_query %s",set_latest)
            if last_deletion_query:
                last_deletion_query.val_date=set_latest
            else:
                last_deletion_query = LipasConfig(key='last_deletion_query',val_date=set_latest)
                session.add(last_deletion_query)
            session.commit()

        return last_deletion_query and last_deletion_query.val_date


def last_import_time(session,set_latest=None):
    last_import = session.query(LipasConfig).filter_by(key = 'last_import').first()

    if set_latest:
        log.info("Setting last_import %s",set_latest)
        if last_import:
            last_import.val_date=set_latest
        else:
            last_import = LipasConfig(key='last_import',val_date=set_latest)
            session.add(last_import)

    return last_import and last_import.val_date


engine=None
connect_url = sqlalchemy.engine.url.URL.create(
    'postgresql+psycopg2',
    username=config.username,
    password=config.password,
    host=config.host,
    port=config.port,
    database = config.db
    )
def connect():
    global engine,ReadySession

    engine = create_engine(connect_url, echo=False)

    # The schema is created by the alembic migrations, see alembic/versions.
    ReadySession = sessionmaker(bind=engine)
    #session = Session()



def sports_places_by_id(session: sqlalchemy.orm.session.Session,sports_place_ids):
    query = session.query(Lipas).filter(Lipas.sports_place_id.in_(sports_place_ids))
    return query

if __name__ == "__main__":
    connect()
    print("latestModifiedLipas()",latestModifiedLipas())
    latest_delete_query_time(datetime.now())
    print("latest_delete_query_time()",latest_delete_query_time())
    print(get_annotation_scores())
    print("guess_annotation_for_type_code(4403)",guess_annotation_for_type_code(4403))
