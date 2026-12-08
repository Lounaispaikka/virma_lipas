-- Restores the view definitions as they were in production on 2026-12-08 (pg_get_viewdef).
-- The appended points_combined columns cannot be removed with CREATE OR REPLACE, so the view is dropped first.

BEGIN;
DROP VIEW public.points_combined;
CREATE VIEW public.points_combined AS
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
    r.hidden
   FROM points r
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
    false AS hidden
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
GRANT SELECT ON public.points_combined TO virmaread;
COMMENT ON VIEW public.points_combined IS 'Shows all classified routes (for geoserver)';
COMMIT;
