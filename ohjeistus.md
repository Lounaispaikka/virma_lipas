# Käyttöohjeet


# Korkealla tasolla

 - Automaation kopioi lippaan tiedot ja poistaa vanhat
 - virma näyttää lippaan tiedot
 - ylläpitäjä hyväksyy uudet pisteet/reitit lippaasta käsin
 - Yllpitäjä korjaa/asettaa luokkametatietoja tarvittaessa 

# Mitä tapahtuu taustalla

Joka yö lipas-integraatio lataa tietokantaan uusimmat päivitykset. 
Samalla se katsoo tietokannasta, olisiko mahdollisia uusia arvauksia jo olemassaolevien kategorisointien perusteella, ja lisää nämä arvaukset tietokantaan nille joissa näitä tietoja ei vielä ole.

# Ylläpitäjälle
 - Uusille kohteille tulee asettaa `class1_fi` ja `class2_fi`-tieto ja asettaa `hidden=false` jos kohteen/reitin haluaa näkyviin. Tämän voi tehdä `lipas_manage`-taulussa (tai suoraan `lipas_annotations`-taulussa):
![lipas_manage](docs/lipas_manage.png)
 - Lippaan kiinnostavat kohteet (LOI, esim. parkkipaikat, nähtävyydet, laavut) käsitellään samoin
   `lipas_loi_manage`-näkymässä: tarkista `class1_fi` ja `class2_fi` (integraatio arvaa ne kohdetyypin
   perusteella) ja aseta `hidden=false`, kun kohteen haluaa näkyviin. Nimettömät LOI-kohteet näytetään
   `class2_fi`-luokan nimellä.
 - Lippaan luonnoksia (vedos) ei tuoda Virmaan koskaan. Kohde tulee näkyviin vasta, kun se on julkaistu Lippaassa.
   Käytöstä poistetut kohteet näkyvät harmaana, ja virheelliseksi merkittyjä ei näytetä.
 - Muita tietoja ei voi muuttaa!
 - Huom. `hidden` tarkoittaa eri asiaa eri tauluissa:
   - `lipas_annotations.hidden`: `true` tai tyhjä (NULL) = kohde ei näy Virmassa lainkaan, `false` = kohde näkyy.
   - `lipas_loi_annotations.hidden` toimii samoin Lippaan kiinnostavien kohteiden (LOI) kohdalla.
   - `points.hidden` / `routes.hidden` (Virman omat kohteet): `true` = kohde on **pois käytöstä**, ja se näytetään
     kartalla harmaana. Sarake ei piilota kohdetta. Kun Virman oma kohde korvataan Lippaan kohteella,
     Virman rivi poistetaan (ks. readme.md).
