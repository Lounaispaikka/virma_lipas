# Virma ← LIPAS integration

Continuous importer that mirrors [LIPAS](https://lipas.fi/) sports place data into the
[Virma](https://virma.fi/) database, so that Virma can show up-to-date points and routes.
The data is enriched with annotations that are maintained in the database.

The other direction (Virma → LIPAS) is handled by
[digiretki_to_lipas](https://github.com/Lounaispaikka/digiretki_to_lipas).

## Suomeksi

Automaatio, joka kopioi [Lipas](https://lipas.fi/) -palvelun liikuntapaikka-aineiston
[Virman](https://virma.fi/) tietokantaan, jotta Virma pystyy näyttämään ajantasaiset
pisteet ja reitit. Kohteiden luokittelu (`class1_fi`, `class2_fi`) ja ylläpitäjän tekemät
muutokset säilytetään tietokannassa.

Käyttöohjeet ylläpitäjälle: [ohjeistus.md](ohjeistus.md).

## How it works

- Every night the importer downloads the LIPAS sports places that have been modified
  since the previous run (or all places in `CITY_CODES` with `FULL_UPDATE=True`, see
  below) and upserts them into the `lipas` table.
- The classification of a place (`class1_fi`, `class2_fi`) is kept in the
  `lipas_annotations` table and is guessed from the classifications of the other
  places of the same LIPAS type.
- An administrator reviews and corrects the classifications, see
  [ohjeistus.md](ohjeistus.md) (in Finnish).
- Places that have been removed in LIPAS are deleted from the database.
- The LIPAS status of every imported place is synced every night from the v2 API
  (`lipas.status`). **Drafts (`planning`) are never imported**: the importer skips them, and
  a place that turns into a draft is deleted.
- LIPAS locations of interest (LOI) are mirrored into `lipas_loi` every night (full sync, only
  `active` point LOIs inside the `CITY_CODES` municipalities, polygon LOIs are left out). Their
  classification is in `lipas_loi_annotations` and is guessed from the LOIs of the same type and
  from the Virma points that were matched to a LOI (`points.lipas_id = 1`, `points.lipas_loi_type`).
- With `DELETE_SHOWN_NATIVES=True` (off by default, on in production since 2026-12-08) the importer
  finally deletes every native Virma `points`/`routes` row whose Lipas copy is shown, so no place is
  drawn twice. See [Swapping a migrated Virma place](#swapping-a-migrated-virma-place-for-its-lipas-copy).

### Incremental and full updates

By default the import is incremental. It asks the LIPAS API for the places
modified since `lipas_config.last_import` (with a one-day safety margin) and for
the places deleted since `lipas_config.last_deletion_query`.

With `FULL_UPDATE=True` the `modifiedAfter` filter is left out of the
`sports-places` request, so every run downloads and upserts all sports places of
the municipalities listed in `CITY_CODES`. Without any city filter the API
returns about 49,000 places, while the default `CITY_CODES` currently give
about 3,800.

A full update is meant for occasional repair runs, for example after the
importer has not run for a while or after new municipalities were added to
`CITY_CODES`. It has some drawbacks:

- it is much slower: in addition to the paging, the importer makes one extra API
  request per place (`/api/sports-sites/<id>`);
- it does not reset the deletion check, so deletions that happened before
  `lipas_config.last_deletion_query` are not re-checked and stale rows from
  before that time are not removed;
- it does not change existing annotations; the classification guesses are only
  made for places that do not have them yet;
- it still skips areas, types marked with `import=false` in `lipas_types`, and
  (with `ONLY_FREE_USE=True`) places that are not free to use, so the database
  is never an exact copy of LIPAS.

## Requirements

- Python 3.12 or newer (developed and tested with 3.15)
- PostgreSQL with PostGIS
- A LIPAS API key is not needed, the importer uses the public API

## Development

Dependencies are managed with [uv](https://docs.astral.sh/uv/).

```shell
cp .env.example .env                        # and edit the database credentials
uv run alembic upgrade head              # run database migrations
uv run lipas-virma-importer              # console script, same as above
```


The settings are read from the environment. For development they can be kept in
a `.env` file in the project root, which is not tracked in git. See
`.env.example` for the available options.

### Database migrations

The schema of the tables of this project is managed with
[Alembic](https://alembic.sqlalchemy.org/), the migrations are in
`alembic/versions`.

```shell
uv run alembic upgrade head                  # apply the migrations
uv run alembic current                       # show the applied revision
uv run alembic check                         # check that the database matches the models
```

An existing database that was created before the migrations were introduced can
be marked as up to date without running them:

```shell
uv run alembic stamp head
```

The database is shared with the other projects of the Virma application, so the
migrations only touch the tables of this project: `class1`, `class2`,
`lipas_config`, `lipas_types`, `lipas`, `lipas_annotations`, `lipas_loi` and
`lipas_loi_annotations`. The views, the
rules and the grants of the other projects are in `database_custom_rules.sql`,
they are not managed by the migrations. TODO: class1 should be handled by virma backend.

### The views are not refreshed by the importer

The importer only writes to the `lipas`, `lipas_annotations` and `lipas_config`
tables. The data that the Virma application reads comes from the
`routes_combined` and `points_combined` views.

The older `REFRESH MATERIALIZED VIEW CONCURRENTLY routes_combined;` instruction
in `ohjeistus.md` only works if the views have been changed into materialized
views, and it fails with *"is not a materialized view"* on the plain views that
are in use.

### `hidden` means "pois käytöstä"

`points.hidden` and `routes.hidden` are badly named. They mean "pois käytöstä" (out of use), not
"hide from the map": the GeoServer styles (`virma_points_notavailable.sld`, `virma_points.sld`,
`virma_points_all.sld`, `virma_routes.sld`) draw such rows greyed out with the rule
"Kohde pois käytöstä". The combined views and the GeoServer layers therefore keep them, and the
flag must not be used to remove places. The meaning is also in the column comments.

`lipas_annotations.hidden` is different: it really does hide a Lipas place. The Lipas part of
both combined views only includes rows with `la.hidden IS FALSE` and a non-empty `class1_fi`, so a
hidden place is not shown at all, not even greyed out:

| Column | `true` | `false` | `NULL` |
|---|---|---|---|
| `points.hidden`, `routes.hidden` | shown greyed out ("pois käytöstä") | shown | shown |
| `lipas_annotations.hidden`, `lipas_loi_annotations.hidden` | not shown | shown (if `class1_fi` is set) | not shown (not reviewed by the admin yet) |

The admin sets these through the `lipas_manage` and `lipas_loi_manage` views (see `ohjeistus.md`).
A Lipas place that is out of use is marked with its status in LIPAS, not with a flag in Virma.
The combined views turn the LIPAS status into Virma's convention:

| `lipas.status` | in the combined views |
|---|---|
| `active` (or NULL, not synced yet) | shown |
| `out-of-service-temporarily`, `out-of-service-permanently` | shown greyed out (`hidden = true`, like "pois käytöstä") |
| `incorrect-data` | not shown |
| `planning` (draft) | never imported |

LOIs are imported only while they are `active`, so all of them are shown normally.

### The GeoServer layers

The `routes_combined` and `points_combined` views exist only for GeoServer.

kartta.virma.fi reads GeoServer (`virma` workspace, `virmaPostGIS` store, data dir
`/mnt/geoserver/data/workspaces/virma/virmaPostGIS` on geoserver, readable as `ubuntu`).
The map is an Oskari view on karttapalvelu.lounaistieto.fi (`oskaridb`), which draws the
per-category WMS layers. Every layer is a GeoServer SQL view of the form

```sql
SELECT P1.… FROM <source> P1
LEFT JOIN (SELECT gid, upkeeper, upkeepinfo FROM <source> WHERE publicinfo='T') P2 ON P1.gid = P2.gid
[WHERE class2_fi = …]
```

The route layers (`virma_reitit_kooste`, `virma_reitit_<class>`) read `routes_combined`. Since
2026-12-08 the point layers read `points_combined` too: `virma_kohteet_kooste` (used by the frontend
for search), `points_virkistyskohteet`, `points_matkailupalvelukohteet`, `virma_ruokailu_yopyminen`,
`virma_uiminen_muut`, `virma_veneily`, `virma_palvelut_varattavat`, `virma_reitinpalvelut`,
`vima_opastus_parkkipaikat` and `virma_kohteet_teijo`. In each SQL view `FROM points` was changed to
`FROM points_combined`, in the main FROM and in the P2 subquery (the originals are backed up in
`ubuntu@geoserver:/home/ubuntu/geoserver_backup_2026-12-08_points_layers`). GeoServer only
re-reads `featuretype.xml` after a catalog reload or a `sudo systemctl restart tomcat9` (about 20 s).

`points_combined` has the columns the point layers need (`address, no_address, ownerclass,
x_eureffin, y_eureffin, zip` were appended on 2026-12-08, see
`sql/2026-12-08b_combined_views_show_out_of_use.sql`). The earlier
`sql/2026-12-08_combined_views_hide_native.sql` also filtered out hidden rows; that was undone.

**Source and LIPAS ids (2026-12-08).** Every layer on the combined views publishes `datasource`
(`lipas` / `notknown` = Virma) and `lipas_id` (LIPAS sports-site id, only for LIPAS rows); the point
layers also publish `lipas_loi_id` (LOI uuid). The `id` column of a native row is a legacy number and is
not published as `lipas_id`. The GetFeatureInfo templates (`content.ftl`: one per point layer, the
store-wide one for the route layers) show a "Tietolähde" row: "Virma-tietokanta", or "Lipas.fi
tietokanta" linking to `https://www.lipas.fi/liikuntapaikat/<lipas_id>` (to lipas.fi for LOIs). Use
`feature.lipas_id.rawValue?c` in templates, `.value` is formatted with Finnish digit grouping.
The workspace files are `tomcat9:tomcat9`, directories `2770`, files `660` (normalised 2026-12-08,
`datastore.xml` holds the database password). Edit them with `sudo` and keep the owner and mode.

Copies of the native tables before any swap: `points_before_migration2026` and
`routes_before_migration2026`, so GeoServer can publish the legacy datasets if ever needed.

**Known issues:**

1. Legacy points and routes (gid < 300000, created before the shared `virma_gid_generator`)
   share 434 gids. 423 of those routes are migrated to LIPAS and disappear with the swap.
2. `virma_uiminen_muut` filters on `'Luonto-tai lintutorni'`, but the class is `'Luonto- tai lintutorni'`,
   so no towers are drawn on that layer.
3. The frontend still asks Oskari for map layers 1300 (luontopolku), 1306, 1349 and 1355,
   which no longer exist ("Layer not found"). Luontopolku routes therefore have no line on the map.

### Swapping a migrated Virma place for its Lipas copy

When a Virma row has been migrated to Lipas (`points.lipas_id`/`routes.lipas_id` > 1, or a point
matched to a LIPAS LOI: `points.lipas_id = 1` and `points.lipas_loi_id`), the native row is
**deleted** and the Lipas copy is shown from the importer side:

```sql
INSERT INTO virma_swap_deleted_routes SELECT * FROM routes WHERE gid = <gid>;   -- backup (LIKE routes + swapped_at), or virma_swap_deleted_points
DELETE FROM routes WHERE gid = <gid>;                                            -- or points
UPDATE lipas_annotations SET hidden = false WHERE sports_place_id = <lipas_id>; -- class1_fi/class2_fi must be set
-- for a LOI: UPDATE lipas_loi_annotations SET hidden = false WHERE loi_id = '<lipas_loi_id>';
```

The swap requires the following:

* The Lipas place is imported into the `lipas` table. The legacy LIPAS list API that the importer
  uses does not return places with status `planning` (drafts). In practice places marked
  `incorrect-data` or out of service are missing too, so these must be fixed in LIPAS first.
  The same holds for LOIs: only `active` ones are in `lipas_loi`.
* The Lipas copy has no SE/EN names, so those are lost on virma.fi. Sports places also have no info
  text or pictures. LOIs carry their LIPAS description and first image.
* There are no pending rows for the place in `points_approval`/`routes_approval`.

Fixes to the data are made in LIPAS only, not in Virma.

#### Automatic swap: `DELETE_SHOWN_NATIVES`

With `DELETE_SHOWN_NATIVES=True` the importer does the delete step itself at the end of every run
(`delete_shown_natives()` in `main.py`): every native row linked to a Lipas place or LOI that
`points_combined`/`routes_combined` currently show is copied to `virma_swap_deleted_points` /
`virma_swap_deleted_routes` and deleted, **whatever its class, image, location or `hidden` value**.
LIPAS is the master: when an admin shows the Lipas copy (`hidden = false` in `lipas_manage` or
`lipas_loi_manage`), the Virma row goes on the next night. The deleted gids are logged at WARNING
level. Rows without a Lipas link (`lipas_id` NULL or 0) are never touched.

Think before showing a Lipas copy: the Virma row's SE/EN names and images do not move to Lipas
automatically, add them in LIPAS first if needed. To restore a row, copy it back from
`virma_swap_deleted_*` (drop the `swapped_at` column) and hide the Lipas copy again, otherwise the
next run deletes it again.

The flag is off by default, so a development database or a new installation never deletes Virma rows
unless asked to. The backup tables must exist before it is turned on (created in production
2026-12-08; `CREATE TABLE virma_swap_deleted_points (LIKE points)` plus a `swapped_at timestamptz
DEFAULT now()` column, the same for routes).

## Production

The importer runs on `geoserver` as the user `lipas`, as a systemd user timer
(nightly at 02:00, catches up after downtime). Lingering is enabled for `lipas`
(`loginctl enable-linger lipas`), so the timer runs without a login session.

Prepare the environment once:

```shell
cd /home/lipas/virma_lipas
uv sync --locked
cp .env.example .env                       # edit the database credentials; production has DELETE_SHOWN_NATIVES=True
uv run alembic upgrade head                 # apply the migrations, if needed
```

`~/.config/systemd/user/lipas-virma-importer.service`
(the environment is not synced again, the lockfile is not updated):

```ini
[Unit]
Description=Virma <- LIPAS importer (virma_lipas)
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=/home/lipas/virma_lipas
ExecStart=/home/lipas/.local/bin/uv run --frozen --no-sync python -m lipas_virma_importer
TimeoutStartSec=6h
```

`~/.config/systemd/user/lipas-virma-importer.timer`:

```ini
[Unit]
Description=Nightly Virma <- LIPAS import

[Timer]
OnCalendar=*-*-* 02:00:00
Persistent=true
RandomizedDelaySec=10m

[Install]
WantedBy=timers.target
```

```shell
systemctl --user daemon-reload
systemctl --user enable --now lipas-virma-importer.timer
systemctl --user start lipas-virma-importer.service     # run now
systemctl --user list-timers                            # next run
journalctl --user -u lipas-virma-importer.service       # logs
```

## Docker

```shell
docker build -t lipas-virma-importer .
docker run --rm --env-file .env lipas-virma-importer
```

The database must be reachable from the container, so `DB_HOST` cannot be
`127.0.0.1` unless the container shares the network with the host
(`docker run --network host`).

## License

MIT — see [LICENSE.md](LICENSE.md).

## Acknowledgements

The project was modified during the [Digiretki](https://tt.utu.fi/sweng/digiretki/) project. Co-funded by the European Union.

<img width="1536" height="343" alt="EU logo" src="https://github.com/user-attachments/assets/9bf00b51-c1d7-4384-8b4b-1d66ff1f88bd" />
