-- 2026-12-08: hide native Virma rows marked hidden, make points_combined a drop-in
-- source for the GeoServer point layers.
--
-- Why: the GeoServer SQL views (virmaPostGIS store) and kartta.virma.fi do not filter
-- on `hidden`, so a hidden native row is still drawn on the map. This blocks swapping a
-- Virma row for its Lipas copy (hide the native row, un-hide the Lipas annotation).
--
-- Changes:
--   * points_combined, routes_combined: native part gets WHERE r.hidden IS NOT TRUE
--     (the Lipas part already filters la.hidden IS FALSE)
--   * points_combined: appends address, no_address, ownerclass, x_eureffin, y_eureffin, zip
--     (columns the GeoServer point layers select from `points`); Lipas rows get NULLs and
--     x/y from the geometry (EPSG:3067 = EUREF-FIN)
-- Columns are only appended, so CREATE OR REPLACE works and grants are kept.
-- The `hidden` column stays in both views for compatibility (now always false).
--
-- Dry run 2026-12-08 in production: points_combined 1677 -> 1675 rows, routes_combined 672 -> 668.
-- Superseded: the hidden filter was undone by 2026-12-08b_combined_views_show_out_of_use.sql (hidden = "pois käytöstä").
-- Rollback: sql/2026-12-08_combined_views_hide_native_rollback.sql
-- Afterwards: GeoServer point layers must be switched FROM points -> FROM points_combined,
-- see readme.md "GeoServer layers".

BEGIN;

CREATE OR REPLACE VIEW public.points_combined AS
SELECT r.gid,
    r.geom,
    r.id,
    r.datasource,
    r.class1_fi,
    r.class1_se,
    r.class1_en,
    r.class2_fi,
    r.class2_se,
    r.class2_en,
    r.name_fi,
    r.name_se,
    r.name_en,
    r.municipali,
    r.subregion,
    r.region,
    r.info_fi,
    r.info_se,
    r.info_en,
    r.chall_clas,
    r.accessibil,
    r.equipment,
    r.www_fi,
    r.www_se,
    r.www_en,
    r.email,
    r.telephone,
        CASE
            WHEN ((r.publicinfo)::boolean IS TRUE) THEN r.upkeeper
            ELSE NULL::character varying
        END AS upkeeper,
        CASE
            WHEN ((r.publicinfo)::boolean IS TRUE) THEN r.upkeepinfo
            ELSE NULL::character varying
        END AS upkeepinfo,
    r.upkeepclas,
    r.shapeestim,
    r.sh_es_date,
    r.sh_es_pers,
    r."timestamp",
    r.updater_id,
    r.special,
    r.munici_nro,
    r.subreg_nro,
    r.region_nro,
    (r.publicinfo)::boolean AS publicinfo,
    r.picture,
    r.www_picture,
    r.hidden,
    r.address,
    r.no_address,
    r.ownerclass,
    r.x_eureffin,
    r.y_eureffin,
    r.zip
   FROM points r
  WHERE (r.hidden IS NOT TRUE)
UNION ALL
 SELECT l.gid,
    l.geom,
    l.sports_place_id AS id,
    'lipas'::virma_datasources AS datasource,
    la.class1_fi,
    cc.class1_se,
    cc.class1_en,
    la.class2_fi,
    cc2.class2_se,
    cc2.class2_en,
    l.name_fi,
    NULL::character varying AS name_se,
    NULL::character varying AS name_en,
    NULL::character varying AS municipali,
    NULL::character varying AS subregion,
    NULL::character varying AS region,
    NULL::text AS info_fi,
    NULL::text AS info_se,
    NULL::text AS info_en,
    NULL::text AS chall_clas,
    NULL::text AS accessibil,
    NULL::text AS equipment,
    l.www AS www_fi,
    NULL::character varying AS www_se,
    NULL::character varying AS www_en,
    l.email,
    NULL::character varying AS telephone,
    NULL::character varying AS upkeeper,
    l.email AS upkeepinfo,
    NULL::character varying AS upkeepclas,
    NULL::character varying AS shapeestim,
    NULL::date AS sh_es_date,
    NULL::character varying AS sh_es_pers,
    (l.last_modified)::date AS "timestamp",
    NULL::character varying AS updater_id,
    NULL::character varying AS special,
    NULL::character varying AS munici_nro,
    NULL::character varying AS subreg_nro,
    NULL::character varying AS region_nro,
    true AS publicinfo,
    NULL::character varying AS picture,
    NULL::character varying AS www_picture,
    false AS hidden,
    NULL::character varying AS address,
    NULL::character varying AS no_address,
    NULL::character varying AS ownerclass,
    st_x(l.geom) AS x_eureffin,
    st_y(l.geom) AS y_eureffin,
    NULL::character varying AS zip
   FROM (((lipas l
     LEFT JOIN lipas_annotations la ON ((l.sports_place_id = la.sports_place_id)))
     LEFT JOIN class1 cc ON (((cc.class1_fi)::text = (la.class1_fi)::text)))
     LEFT JOIN class2 cc2 ON (((cc2.class2_fi)::text = (la.class2_fi)::text)))
  WHERE ((la.hidden IS FALSE) AND ((la.class1_fi)::text <> ''::text) AND (l.geom_type = 'point'::geometrytype));

CREATE OR REPLACE VIEW public.routes_combined AS
SELECT r.gid,
    r.geom,
    r.id,
    r.datasource,
    r.class1_fi,
    r.class1_se,
    r.class1_en,
    r.class2_fi,
    r.class2_se,
    r.class2_en,
    r.name_fi,
    r.name_se,
    r.name_en,
    r.municipali,
    r.subregion,
    r.region,
    r.info_fi,
    r.info_se,
    r.info_en,
    r.chall_clas,
    r.length_m,
    r.accessibil,
    r.www_fi,
    r.www_se,
    r.www_en,
    r.email,
    r.telephone,
        CASE
            WHEN ((r.publicinfo)::boolean IS TRUE) THEN r.upkeeper
            ELSE NULL::character varying
        END AS upkeeper,
        CASE
            WHEN ((r.publicinfo)::boolean IS TRUE) THEN r.upkeepinfo
            ELSE NULL::character varying
        END AS upkeepinfo,
    r.upkeepclas,
    r.shapeestim,
    r.sh_es_date,
    r.sh_es_pers,
    r."timestamp",
    r.updater_id,
    r.special,
    r.munici_nro,
    r.subreg_nro,
    r.region_nro,
    (r.publicinfo)::boolean AS publicinfo,
    r.picture,
    r.www_picture,
    r.hidden
   FROM routes r
  WHERE (r.hidden IS NOT TRUE)
UNION ALL
 SELECT l.gid,
    l.geom,
    l.sports_place_id AS id,
    'lipas'::virma_datasources AS datasource,
    la.class1_fi,
    cc.class1_se,
    cc.class1_en,
    la.class2_fi,
    cc2.class2_se,
    cc2.class2_en,
    l.name_fi,
    NULL::character varying AS name_se,
    NULL::character varying AS name_en,
    NULL::character varying AS municipali,
    NULL::character varying AS subregion,
    NULL::character varying AS region,
    NULL::text AS info_fi,
    NULL::text AS info_se,
    NULL::text AS info_en,
    NULL::text AS chall_clas,
    l.length_m,
    NULL::text AS accessibil,
    l.www AS www_fi,
    NULL::character varying AS www_se,
    NULL::character varying AS www_en,
    l.email,
    NULL::character varying AS telephone,
    NULL::character varying AS upkeeper,
    l.email AS upkeepinfo,
    NULL::character varying AS upkeepclas,
    NULL::character varying AS shapeestim,
    NULL::date AS sh_es_date,
    NULL::character varying AS sh_es_pers,
    (l.last_modified)::date AS "timestamp",
    NULL::character varying AS updater_id,
    NULL::character varying AS special,
    NULL::character varying AS munici_nro,
    NULL::character varying AS subreg_nro,
    NULL::character varying AS region_nro,
    true AS publicinfo,
    NULL::character varying AS picture,
    NULL::character varying AS www_picture,
    false AS hidden
   FROM (((lipas l
     LEFT JOIN lipas_annotations la ON ((l.sports_place_id = la.sports_place_id)))
     LEFT JOIN class1 cc ON (((cc.class1_fi)::text = (la.class1_fi)::text)))
     LEFT JOIN class2 cc2 ON (((cc2.class2_fi)::text = (la.class2_fi)::text)))
  WHERE ((la.hidden IS FALSE) AND ((la.class1_fi)::text <> ''::text) AND (l.geom_type = 'route'::geometrytype));

COMMIT;
