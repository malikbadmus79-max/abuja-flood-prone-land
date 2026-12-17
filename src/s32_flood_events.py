"""Phase 4 step 1: event log of reported flood events in the FCT, 2010-2026 (one row per place per event).

Every row was read from the source page itself (fetched December 2026; robots.txt respected, no paywall bypassed).
Quotes are verbatim and under 15 words. Pages that refused automated access (HTTP 403) were not used; they are
listed in flood_sources_not_accessible.csv. Items found but not kept are in flood_events_rejected.csv with a reason.

Geocoding (recorded per row in geocode_method / geocode_note):
- osm:<name>       named OSM point or polygon (HOT Raw Data API snapshots, src/s31_osm_named.py and Phase 1b).
- grid3:<names>    GRID3 school / health facility points named after the community. The point is the centroid of the
                   listed facilities after dropping any more than 1 km from their median. It is a proxy for the village.
- street:<name>@<anchor>  the point on the named OSM street nearest the named OSM anchor (the district it was reported in).
- manual           Trademore pin, as Phase 1b (property-listing GPS pin; the OSM polygon is misplaced).
- mid:<a>|<b>      midpoint of two OSM points (for a bridge reported as "linking A and B").
Precision classes: exact point / street / neighbourhood / ward. Ward-level rows stay in the log but are not tested.
Hold-out: rows geocoded to one of the 7 Phase 1b sanity places (by name), or within 1 km of one, are flagged used_in_tuning.
Outputs: data/processed/flood_events.csv, flood_events_rejected.csv, flood_sources_not_accessible.csv.
"""
import ast

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from src.config import CRS_METRIC, FCT_BOUNDARY, FCT_COUNCILS, FCT_WARDS, INTERIM, PROCESSED
from src.grid import G30, read

ACCESSED = "2026-12-14"
TUNING_NAMES = ["trademore", "lugbe", "lokogoma", "galadimawa", "yangoji", "kwali", "jabi"]
TUNING_RADIUS_M = 1000.0

# ---------------------------------------------------------------- sources (all read in full, Dec 2026)
DT_0910_PLACEHOLDER = "Daily Trust, 10 Sep 2026 (URL held privately; the article names a person)"
S = {
    "eagle_2014": ("https://theeagleonline.com.ng/downpour-abuja-bridge-collapses", "The Eagle Online (NAN)", "2014-08-22"),
    "dt_2017_nyanya": ("https://dailytrust.com/?p=128111", "Daily Trust", "2017-06-21"),
    "thisday_2017": ("https://www.thisdaylive.com/2017/08/18/flood-kills-family-of-three-killed-in-abuja/", "ThisDay", "2017-08-18"),
    "dt_2017_lokogoma": ("https://dailytrust.com/?p=137741", "Daily Trust", "2017-08-30"),
    "tribune_2019": ("https://tribuneonlineng.com/flood-of-fury-fearful-lokogoma-residents-cry-for-help/", "Nigerian Tribune", "2019-06-23"),
    "dt_2019_efab": ("https://dailytrust.com/?p=705200", "Daily Trust", "2019-07-29"),
    "dt_2019_photo": ("https://dailytrust.com/?p=703943", "Daily Trust", "2019-07-25"),
    "tvc_2019": ("https://www.tvcnews.tv/flood-destroys-abuja-houses-renders-many-homeless", "TVC News", "2019-07-26"),
    "blueprint_2019": ("https://blueprint.ng/updated-tragedy-in-abuja-as-unidentified-man-car-drown-in-flood/", "Blueprint", "2019-08-03"),
    "thisday_2020": ("https://thisdaylive.com/index.php/2020/07/26/flood-submerges-abuja-kills-three-five-missing", "ThisDay", "2020-07-26"),
    "dt_2020_giri": ("https://dailytrust.com/floods-kill-10-in-suleja-5-in-gwagwalada/", "Daily Trust", "2020-07-26"),
    "bday_2020": ("https://businessday.ng/news/article/rain-wreaks-havoc-as-3-people-die-properties-destroyed-in-abuja/", "BusinessDay", "2020-07-25"),
    "dt_2020_30": ("https://dailytrust.com/?p=838068", "Daily Trust", "2020-08-01"),
    "dt_2020_agony": ("https://dailytrust.com/agony-of-gwagwalada-flood-victims/", "Daily Trust", "2020-08-29"),
    "channels_2020_07": ("https://www.channelstv.com/2020/07/27/mother-four-children-killed-in-abuja-flood/", "Channels TV", "2020-07-27"),
    "channels_2020_09": ("https://www.channelstv.com/2020/09/01/photos-flooding-ravages-abuja-community/", "Channels TV", "2020-09-01"),
    "icir_2021": ("https://www.icirnigeria.org/?p=121288", "The ICIR", "2021-05-15"),
    "dt_2021": ("https://dailytrust.com/?p=988853", "Daily Trust", "2021-09-14"),
    "channels_2021": ("https://www.channelstv.com/2021/09/13/three-killed-as-flood-hits-estate-in-abuja/", "Channels TV", "2021-09-13"),
    "nlawyer_2021": ("https://thenigerialawyer.com/four-dead-cars-swept-away-as-flood-wreaks-havoc-in-abuja/", "TheNigeriaLawyer", "2021-09-14"),
    "gazette_2021": ("https://gazettengr.com/four-dead-properties-destroyed-as-flood-washes-out-abuja-estate/", "Peoples Gazette", "2021-09-13"),
    "whistler_2022": ("https://thewhistler.ng/abuja-community-where-flood-kills-residents-every-year-begs-fg-to-come-to-their-aid/", "The Whistler", "2022-05-05"),
    "thisday_2023_fema": ("https://www.thisdaylive.com/2023/01/09/24714-persons-affected-by-floods-in-fct-in-2022-says-fema/", "ThisDay (FEMA figures)", "2023-01-09"),
    "gazette_2023_fema": ("https://gazettengr.com/about-25000-persons-suffered-flooding-in-2022-fema/", "Peoples Gazette (NAN; FEMA figures)", "2023-01-08"),
    "icir_2023": ("https://www.icirnigeria.org/?p=186677", "The ICIR", "2023-07-01"),
    "dt_2023_lecturer": ("https://dailytrust.com/?p=1262872", "Daily Trust", "2023-06-26"),
    "dt_2023_yangoji": ("https://dailytrust.com/?p=1266642", "Daily Trust", "2023-07-04"),
    "dt_2023_okada": ("https://dailytrust.com/?p=1274046", "Daily Trust", "2023-07-19"),
    "dt_2024": ("https://dailytrust.com/?p=1491808", "Daily Trust (NAN)", "2024-06-24"),
    "nema_2025": ("https://nema.gov.ng/nema-coordinates-relief-distribution-for-flood-victims-in-abaji-area-council/", "NEMA", "2025-09-16"),
    "dt_2026_eco": ("https://dailytrust.com/?p=1912280", "Daily Trust", "2026-06-02"),
    "dt_2026_0816": ("https://dailytrust.com/?p=1941095", "Daily Trust", "2026-08-16"),
    "dt_2026_0817": ("https://dailytrust.com/?p=1941241", "Daily Trust", "2026-08-17"),
    "legit_2026": ("https://www.legit.ng/nigeria/1725488-floods-submerge-cars-leave-residents-stranded-abuja/", "Legit.ng", "2026-08-16"),
    "dt_2026_mansions": ("https://allafrica.com/stories/202608190065.html", "Daily Trust (via AllAfrica)", "2026-08-18"),
    "vanguard_2026": ("https://allafrica.com/stories/202608240811.html", "Vanguard (via AllAfrica)", "2026-08-23"),
    # The article names a person: its URL is held privately in data/private/event_urls.csv (git-ignored) and is
    # in no tracked file; this placeholder stands in for it downstream (docs/sources.md, section 16f).
    "dt_2026_0910": (DT_0910_PLACEHOLDER, "Daily Trust", "2026-09-10"),
}

# ---------------------------------------------------------------- events: one row per place per event
# (event_id, event_date, date_note, place_as_reported, precision, geocode, source, quote, deaths, displaced, cause)
E = [
    ("E2014-08-22", "2014-08-22", "'on Friday', article of 22 Aug 2014", "Tasha 2 bridge, Gwa Gwa area", "neighbourhood",
     "grid3:LEA Primary School Tasha|Una Tasha Clinic ( Gwagwa )", "eagle_2014",
     "A portion of the Tasha 2 bridge in the Gwa Gwa area", "", "", "residents: lack of drainage (roads)"),
    ("E2017-06-16", "2017-06-16", "'last Friday', article of Wed 21 Jun 2017", "Gbagalape, a suburb of Nyanya", "neighbourhood",
     "grid3:LEA Nursery and Primary School Gbagalape|Junior Secondary School Gbagalape|Gbagalape Primary Health Centre",
     "dt_2017_nyanya", "killed by flood waters after a heavy downpour at Gbagalape, a suburb of Nyanya", "2", "", "heavy downpour"),
    ("E2017-08-17", "2017-08-17", "'yesterday' (ThisDay 18 Aug); 'August 17, 2017' (Daily Trust 30 Aug)", "Lokogoma Village",
     "neighbourhood", "osm:Basic Estate, Lokogoma", "thisday_2017", "claimed the lives of a family of three at the Lokogoma Village",
     "3", "", "FEMA: heavy rainfall overwhelmed the canal"),
    ("E2017-08-17", "2017-08-17", "as above", "Galadimawa-Lokogoma communities", "neighbourhood", "osm:Galadimawa", "thisday_2017",
     "evacuated the affected Galadimawa- Lokogoma communities", "", "", "FEMA: heavy rainfall overwhelmed the canal"),
    ("E2019-06-06", "2019-06-06", "'June 6, 2019 flooding'", "Lokogoma District", "neighbourhood", "osm:Basic Estate, Lokogoma",
     "tribune_2019", "due to the flooding in the area, which has always claimed lives", "1", "",
     "committee: developers diverted River Kabusa and constricted River Wumba"),
    ("E2019-07-25", "2019-07-25", "'Thursday, July 25'", "Efab Estate, Lokogoma District", "neighbourhood", "osm:Basic Estate, Lokogoma",
     "dt_2019_efab", "in the Efab Estate, most of the houses near the major waterway get flooded", "",
     "more than 38 houses affected", "buildings on waterways; unchannelled stream"),
    ("E2019-08-02", "2019-08-02", "'Friday morning', article of 3 Aug 2019", "Galadimawa round-about road", "neighbourhood",
     "osm:Galadimawa", "blueprint_2019", "a flooded portion around Galadimawa round-about road", "1", "",
     "early-morning downpour; road and gully canal flooded"),
    ("E2020-07-25", "2020-07-25", "'on Saturday' (ThisDay, BusinessDay); Daily Trust 29 Aug 2020 gives July 28", "Giri community",
     "neighbourhood", "grid3:LEA Primary School Giri|Giri Clinic And Maternity", "dt_2020_giri",
     "drowned in a heavy flood in Giri community in the area council", "5", "four houses submerged (one resident)",
     "FEMA: people built on a flood plain"),
    ("E2020-07-25", "2020-07-25", "as above", "Zuba", "neighbourhood",
     "grid3:LEA Primary School Zuba|UBE Primary School Zuba|Zuba Primary Health Centre", "thisday_2020",
     "the worst affected areas were Zuba, Dei- Dei, Giri, Angwan Tiv, Dawaki", "3",
     "over 100 houses along the waterways affected (BusinessDay)", "overflowing riverbanks; building along waterways"),
    ("E2020-07-25", "2020-07-25", "as above", "Dei-Dei", "neighbourhood",
     "grid3:Dei Dei Comprehensive Health Center|Dei Dei Primary Health Centre", "thisday_2020",
     "the worst affected areas were Zuba, Dei- Dei, Giri, Angwan Tiv, Dawaki", "", "", "overflowing riverbanks"),
    ("E2020-07-25", "2020-07-25", "as above", "Angwan Dodo", "neighbourhood",
     "grid3:LEA Primary School Anguwan Dodo|Anguwa Dodo Primary Health Centre|Primary School Ang Dodo", "thisday_2020",
     "Abattoir and Angwan Dodo of the FCT", "", "", ""),
    ("E2020-07-25", "2020-07-25", "as above", "Dagiri (close to the river bank, Gwagwalada)", "neighbourhood",
     "grid3:LEA Primary School Dagiri|Government Day Secondary School Dagiri|Dagiri Comprehensive Health Centre", "dt_2020_30",
     "The village head of Dagiri, another affected area", "", "houses near the river bank destroyed",
     "Minister of State: building houses on waterways"),
    ("E2020-07-25", "2020-07-25", "as above", "Gwagwalada Bridge", "street", "bridge:Gwagwalada", "dt_2020_30",
     "the flood submerged the Gwagwalada Bridge and a hotel and destroyed properties.", "", "", ""),
    ("E2020-07-25", "2020-07-25", "as above", "Gwagwalada", "ward", "osm:Gwagwalada", "dt_2020_30",
     "The flood has damaged a lot of houses and property, especially at Gwagwalada", "", "", "building on waterways"),
    ("E2020-08-26", "2020-08-26", "'On August 26'", "Trademoore Estate, Lugbe", "neighbourhood", "manual", "channels_2020_09",
     "On August 26, torrential rainfall hit Trademoore Estate, Lugbe, Abuja, leading to flooding.", "1", "", ""),
    ("E2020-09-20", "2020-09-20", "'FRIDAY, September 20, 2020' (as printed)", "Tungan Madaki (river crossing, Jiwa)",
     "neighbourhood", "grid3:LEA Primary School Tungan Madaki|Islamic School Tungan Madaki|Junior Secondary School Tungan Madaki|"
     "Tungan Madaki Primary Health Centre", "icir_2021",
     "encountered a massive flood across the river resulting from a heavy downpour", "", "bridge collapsed",
     "heavy downpour; erosion cut off the bridge"),
    ("E2021-09-12", "2021-09-12", "'Sunday night' / 'Sunday, Sept. 12'", "Trademore Estate, Lugbe", "neighbourhood", "manual", "dt_2021",
     "a flood-ravaged Trademore Estate, Lugbe, a suburb of Abuja Metropolis.", "4", "166 houses affected (FEMA)", "heavy rainfall"),
    ("E2021-09-12", "2021-09-12", "as above", "Lugbe community", "ward", "osm:CBN Quaters Lugbe Phase 2", "nlawyer_2021",
     "Trademoore, Light Gold and Wisdom Estates, as well as Lugbe community were heavily flooded", "", "", ""),
    ("E2022-05-04", "2022-05-04", "'Wednesday's downpour', article of Thu 5 May 2022", "Damangaza, Lokogoma District", "neighbourhood",
     "grid3:L E A Primary School Damangaza|Damagaza Primary Health Centre", "whistler_2022",
     "The flood affected Dogongada, Damangaza in Lokogoma District", "0", "several houses submerged", "heavy rain"),
    ("E2022-FEMA-1", "2022", "FEMA 2022 summary, 'first flood' (month not stated)", "Ebano Hudu road by Damagaza River",
     "neighbourhood", "grid3:L E A Primary School Damangaza|Damagaza Primary Health Centre", "gazette_2023_fema",
     "In AMAC, 6,876 persons were affected in the first flood at Ebano Hudu Road", "0", "6,876 affected (first flood, AMAC)", ""),
    ("E2022-FEMA-1", "2022", "as above", "Efab Estate, Lokogoma", "neighbourhood", "osm:Basic Estate, Lokogoma", "gazette_2023_fema",
     "first flood at Ebano Hudu Road by Damagaza River, Efab Estate, Lokogoma", "0", "", ""),
    ("E2022-FEMA-1", "2022", "as above", "Trademore Estate, Lugbe", "neighbourhood", "manual", "gazette_2023_fema",
     "Efab Estate, Lokogoma, Apo Dutsen Expressway, Carters Court, Apo and Trademore Estate, Lugbe,", "0", "", ""),
    ("E2022-FEMA-2", "2022", "FEMA 2022 summary, 'second flood'", "Efab Estate Lokogoma", "neighbourhood", "osm:Basic Estate, Lokogoma",
     "thisday_2023_fema", "in Lokogoma Carters Court Apo, Efab Estate Lokogoma, Nnamdi Azikiwe expressway by Lugbe,", "0", "", ""),
    ("E2022-FEMA", "2022", "FEMA 2022 summary (Bwari)", "Dutsen Makaranta by police signpost", "neighbourhood",
     "grid3:Dutse Makaranta Primary Health Centre", "thisday_2023_fema",
     "the flood affected 2,058 persons at Dutsen Makaranta by police signpost,", "0", "343 households displaced (Bwari)", ""),
    ("E2022-FEMA", "2022", "FEMA 2022 summary (Abaji)", "Abattoir behind Sarkin Powa, Abaji", "neighbourhood",
     "grid3:Abattoir Primary Health Centre", "thisday_2023_fema", "2,280 persons were affected at abattoir behind Sarkin Powa,", "",
     "380 displaced, 23 houses damaged (Abaji)", ""),
    ("E2023-06-23", "2023-06-23", "'on Friday, June 23'", "Trademore estate, Lugbe area", "neighbourhood", "manual", "icir_2023",
     "a flash flood in Trademore estate in the Lugbe area", "1+", "116 houses affected (FEMA, Daily Trust)",
     "residents: poor drainage; blocked drains; small bridge at the gate"),
    ("E2023-07-04", "2023-07-04", "'early hours of Tuesday', article of Tue 4 Jul 2023", "Yangoji community, Kwali", "neighbourhood",
     "grid3:Nomadic Primary School Yangoji|LEA Alheri Primary School Yangoji|LEA Primary School Yangoji|Yangoji Fsp", "dt_2023_yangoji",
     "Several houses and farmlands were submerged at Yangoji community in Kwali area council", "", "several mud houses collapsed", ""),
    ("E2023-07-18", "2023-07-18", "'on Tuesday evening', article of Wed 19 Jul 2023", "Chikakore axis of Kubwa", "neighbourhood",
     "grid3:Chikakore Primary Health Centre", "dt_2023_okada", "swept away by flood in Chikakore axis of Kubwa", "1 missing", "",
     "rider tried to cross a culvert used as a makeshift bridge"),
    ("E2023-07-late", "2023-07", "'later that month' after 4 July 2023 (Daily Trust 2 Jun 2026)", "Trademore Estate", "neighbourhood",
     "manual", "dt_2026_eco", "widespread flooding across Trademore Estate, Clobek Estate, Wisdom Estate, Airport Road, Galadimawa and Lokogoma",
     "", "", "engineer quoted: clogged drainage"),
    ("E2023-07-late", "2023-07", "as above", "Galadimawa", "neighbourhood", "osm:Galadimawa", "dt_2026_eco",
     "widespread flooding across Trademore Estate, Clobek Estate, Wisdom Estate, Airport Road, Galadimawa and Lokogoma", "", "", ""),
    ("E2023-07-late", "2023-07", "as above", "Lokogoma", "neighbourhood", "osm:Basic Estate, Lokogoma", "dt_2026_eco",
     "widespread flooding across Trademore Estate, Clobek Estate, Wisdom Estate, Airport Road, Galadimawa and Lokogoma", "", "", ""),
    ("E2024-06-24", "2024-06-24", "'Monday morning', article of Mon 24 Jun 2024", "Trademore Estate, Lugbe Area", "neighbourhood",
     "manual", "dt_2024", "Trademore Estate in the Lugbe Area of Abuja has been overtaken by flood.", "0",
     "houses near the gate flooded to window level", "residents: water channelled from adjoining estates"),
    ("E2025-09", "2025-09", "'recent flooding', relief distributed 16 Sep 2025", "Yaba community, Abaji", "neighbourhood",
     "grid3:Yaba Primary Health Centre", "nema_2025", "recent flooding in Yaba community of Abaji Area Council", "", "", ""),
    ("E2026-05", "2026-05", "'Recent rains', article of 2 Jun 2026", "Jabi Under Bridge", "neighbourhood", "osm:Jabi District",
     "dt_2026_eco", "Recent rains left portions of Jabi Under Bridge, Utako, Wuse", "", "", "engineer quoted: clogged drainage"),
    ("E2026-05", "2026-05", "as above", "Utako", "neighbourhood", "osm:Utako District", "dt_2026_eco",
     "Recent rains left portions of Jabi Under Bridge, Utako, Wuse", "", "", ""),
    ("E2026-05", "2026-05", "as above", "Berger Junction", "street", "osm:Berger", "dt_2026_eco",
     "Wuse, Berger Junction and Aminu Kano Crescent waterlogged", "", "", ""),
    ("E2026-05", "2026-05", "as above", "Aminu Kano Crescent", "street", "street:Aminu Kano Crescent@Wuse II District", "dt_2026_eco",
     "Wuse, Berger Junction and Aminu Kano Crescent waterlogged", "", "", ""),
    ("E2026-05", "2026-05", "as above", "Wuse", "ward", "osm:Wuse District", "dt_2026_eco",
     "Wuse, Berger Junction and Aminu Kano Crescent waterlogged", "", "", ""),
    ("E2026-08-15", "2026-08-15", "'on Saturday' (Daily Trust 16 Aug 2026); 'August 16' in Daily Trust 10 Sep", "Adetokunbo Ademola Crescent, Wuse 2",
     "street", "street:Adetokunbo Ademola Crescent@Wuse II District", "dt_2026_0816",
     "Several locations recorded severe flooding, including Adetokunbo Ademola Crescent in Wuse 2,", "0", "vehicles submerged", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Delight Event Centre area, Gudu", "neighbourhood", "osm:Gudu District", "dt_2026_0816",
     "the area around Delight Event Centre in Gudu", "0", "vehicles submerged", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Efab Estate, Lokogoma", "neighbourhood", "osm:Basic Estate, Lokogoma", "dt_2026_0816",
     "and parts of Efab Estate in Lokogoma.", "0", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Bridge linking Gaduwa and Durumi", "neighbourhood",
     "mid:Gaduwa Estate Bus Stop|Durumi District", "dt_2026_0816",
     "The bridge linking Gaduwa and Durumi was also overwhelmed by floodwater,", "0", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Bridge around the Diamond Bank area, Wuse 2", "street", "osm:Diamond", "dt_2026_0817",
     "a bridge around the Diamond Bank area of Wuse 2 was almost submerged,", "0", "",
     "engineer quoted: clogged drainage; illegal developments on drainage paths"),
    ("E2026-08-15", "2026-08-15", "as above", "Wuse 1", "neighbourhood", "osm:Wuse District", "dt_2026_0817",
     "Among the worst-affected areas were Wuse 1 and Wuse 2 in the city centre,", "0", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Katampe", "neighbourhood", "osm:Katampe District", "dt_2026_0910",
     "flooding was reported in Wuse 2, Katampe, Mabushi, Lugbe, Nyanya,", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Mabushi", "neighbourhood", "osm:Mabushi District", "dt_2026_0910",
     "flooding was reported in Wuse 2, Katampe, Mabushi, Lugbe, Nyanya,", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Wuye", "neighbourhood", "osm:Wuye District", "dt_2026_0910",
     "Gwarinpa, Asokoro, Maitama, Utako, Wuye, Gudu and around the bridge linking Gaduwa and Durumi.", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Utako", "neighbourhood", "osm:Utako District", "dt_2026_0910",
     "Gwarinpa, Asokoro, Maitama, Utako, Wuye, Gudu and around the bridge linking Gaduwa and Durumi.", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Lugbe", "ward", "osm:CBN Quaters Lugbe Phase 2", "dt_2026_0910",
     "flooding was reported in Wuse 2, Katampe, Mabushi, Lugbe, Nyanya,", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Nyanya", "ward", "osm:Nyanya", "dt_2026_0910",
     "flooding was reported in Wuse 2, Katampe, Mabushi, Lugbe, Nyanya,", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Gwarinpa", "ward", "osm:Gwarinpa", "dt_2026_0910",
     "Gwarinpa, Asokoro, Maitama, Utako, Wuye, Gudu and around the bridge linking Gaduwa and Durumi.", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Asokoro", "ward", "osm:Asokoro District", "dt_2026_0910",
     "Gwarinpa, Asokoro, Maitama, Utako, Wuye, Gudu and around the bridge linking Gaduwa and Durumi.", "", "", ""),
    ("E2026-08-15", "2026-08-15", "as above", "Maitama", "ward", "osm:Maitama District", "dt_2026_0910",
     "Gwarinpa, Asokoro, Maitama, Utako, Wuye, Gudu and around the bridge linking Gaduwa and Durumi.", "", "", ""),
    ("E2026-08-18", "2026-08-18", "'by 10pm last Tuesday', article of 23 Aug 2026", "Guzape", "neighbourhood", "osm:Guzape District",
     "vanguard_2026", "It came for Asokoro, Maitama and Guzape and Katampe.", "", "houses sunk; gates removed",
     "structures built on waterways; outdated, silted drainage; hills cut and built on"),
    ("E2026-08-18", "2026-08-18", "as above", "Katampe", "neighbourhood", "osm:Katampe District", "vanguard_2026",
     "It came for Asokoro, Maitama and Guzape and Katampe.", "", "", "as above"),
    ("E2026-08-18", "2026-08-18", "as above", "Lokogoma", "neighbourhood", "osm:Basic Estate, Lokogoma", "vanguard_2026",
     "caused serious upset in the city's prime towns-Asokoro, Maitama, Guzape, Lokogoma, Garki and Wuse.", "", "", "as above"),
    ("E2026-08-18", "2026-08-18", "as above", "Asokoro", "ward", "osm:Asokoro District", "vanguard_2026",
     "It came for Asokoro, Maitama and Guzape and Katampe.", "", "", "as above"),
    ("E2026-08-18", "2026-08-18", "as above", "Maitama", "ward", "osm:Maitama District", "vanguard_2026",
     "It came for Asokoro, Maitama and Guzape and Katampe.", "", "", "as above"),
    ("E2026-08-18", "2026-08-18", "as above", "Garki", "ward", "osm:Garki District", "vanguard_2026",
     "caused serious upset in the city's prime towns-Asokoro, Maitama, Guzape, Lokogoma, Garki and Wuse.", "", "", "as above"),
    ("E2026-08-18", "2026-08-18", "as above", "Wuse", "ward", "osm:Wuse District", "vanguard_2026",
     "caused serious upset in the city's prime towns-Asokoro, Maitama, Guzape, Lokogoma, Garki and Wuse.", "", "", "as above"),
    # Phase 5b: street, landmark and the missing person's details withheld (they could identify the person); the point
    # is the one geocoded in Phase 4c, kept as fixed coordinates so the analysis is unchanged.
    ("E2026-09-09", "2026-09-09", "'on Wednesday', article of Thu 10 Sep 2026", "Gwagwalada town (street withheld)",
     "street", "fixed:288024.7081329727,989410.2380274147", "dt_2026_0910", "fell into a flooded culvert as they attempted to cross a double-cell culvert",
     "one person missing", "", "FCTA: inadequate drainage, undersized bridges, obstructed waterways"),
]

# ---------------------------------------------------------------- Phase 4c clean-up (second peer review)
# Every row of E keeps its row_id. Rows removed by a rule stay in flood_events.csv with status "merged" / "removed"
# and the rule; analyses use kept_events(). The rules are listed in docs/archive/04_validation.md (section 1).
RULES = {
    "R1": "One source, one event: an undated annual agency tally (FEMA 2022, reported by ThisDay and Peoples Gazette) is "
          "one event, and each place in it appears once.",
    "R2": "An undated row at the same point and in the same year as a dated event is taken to be that flood (it is not "
          "counted twice).",
    "R3": "Within one event, points less than 100 m apart are one place; the row whose report states a cause is kept.",
    "R4": "One named unit, one precision class: 'Wuse 1' is Wuse (I) District, the unit already coded ward-level in rows "
          "38 and 60 (one OSM district node), so it is ward-level too and is not tested.",
    "R5": "A retrospective report is kept only if it dates the flood to a day or matches a contemporaneous dated report. "
          "The July 2023 rows from a June 2026 article ('later that month') do neither and are removed.",
    "R6": "Reports less than two days apart that name at least one of the same places are one storm. Daily Trust "
          "(10 Sep 2026) dates its list 'On August 16' and shares Wuse 2, Gudu and the Gaduwa-Durumi bridge with the Daily "
          "Trust report (16 Aug) of the Saturday 15 August storm, so its rows are assigned to 15 Aug.",
    "R7": "Reports more than a day apart are separate storms unless a source joins them. The same Daily Trust article "
          "describes 'another major flooding episode later in August' in Asokoro, Maitama, Guzape, Lokogoma, Garki and "
          "Wuse: the places of Vanguard's 'last Tuesday' (18 Aug). So 15 Aug and 18 Aug are two events.",
    "R8": "Relative dates are resolved from the publication date ('on Wednesday' in a Thursday article is the day "
          "before); 'recent' in a contemporaneous article is the month before publication.",
}
EVENT_ID_FIX = {"E2022-FEMA-1": "E2022-FEMA", "E2022-FEMA-2": "E2022-FEMA"}  # R1
MERGED = {  # row_id: (kept row_id or None, rule, detail)
    23: (21, "R1", "FEMA 2022 Efab Estate tally, reported again by ThisDay ('second flood', undated)"),
    20: (19, "R2", "FEMA 2022 'first flood' at Damangaza (undated); same point as the dated 4 May 2022 Damangaza flood"),
    39: (43, "R3", "Adetokunbo Ademola Crescent point lies 58 m from the Diamond Bank bridge point (same event)"),
    29: (None, "R5", "July 2023, from a June 2026 retrospective"),
    30: (None, "R5", "July 2023, from a June 2026 retrospective"),
    31: (None, "R5", "July 2023, from a June 2026 retrospective"),
}
PRECISION_FIX = {44: ("ward", "R4")}
# Sensitivity only (not the headline): places named by a bridge, culvert or river crossing, snapped to the crossing.
SNAP_ROWS = (1, 13, 16, 42, 43, 61)
SNAP_PATTERN = r"(?i)\bbridge\b|\bculvert\b|river crossing"
SNAP_MAX_M = 1000.0


def kept_events(ev=None):
    """The cleaned event log: rows with status 'kept' only."""
    ev = pd.read_csv(PROCESSED / "flood_events.csv") if ev is None else ev
    return ev[ev["status"] == "kept"].copy()


# ---------------------------------------------------------------- rejected items (found, read, not kept)
R = [
    ("2018-06-02", "Kokosu (border community)", "https://thesun.ng/2-die-in-abuja-flood/", "The Sun", "outside FCT",
     "described as a border community between the FCT and Nasarawa State; the vehicle and victims were on the Nasarawa side; no FCT place named"),
    ("2020-07-25", "Suleja, Rafin-Sanyi, Madalla", S["dt_2020_giri"][0], "Daily Trust", "outside FCT", "Niger State"),
    ("2017-06-16", "Kabayi, Mararaba", S["dt_2017_nyanya"][0], "Daily Trust", "outside FCT", "Mararaba is in Nasarawa State"),
    ("2009", "Kubwa (Phase 3), Gado Nasco road", "https://dailytrust.com/?p=282320", "Daily Trust", "outside time window",
     "floods of 2006 and 2009, before 2010"),
    ("2009", "Kubwa Phase 3", "https://dailytrust.com/?p=286524", "Daily Trust", "outside time window", "'last year' in an article of June 2010"),
    ("2014-08-22", "Moshood Abiola Road; Mbora District", S["eagle_2014"][0], "The Eagle Online", "too vague",
     "described as congestion and a pool of water on a road, not as flooding of a place"),
    ("2017-08-17", "Lokogoma District", S["dt_2017_lokogoma"][0], "Daily Trust", "duplicate", "same event and place as the ThisDay row (Lokogoma Village)"),
    ("before 2017-08", "Dei-Dei (earlier death)", S["thisday_2017"][0], "ThisDay", "too vague", "earlier incident, no date"),
    ("2017 (undated)", "Gwarinpa, Hulumi, Zhiko, Gada-Biyu, Abattoir (Abaji), Abattoir-Zango, Karu, Emeka Anyaokwu Street",
     "https://dailytrust.com/?p=129695", "Daily Trust", "too vague", "general feature; no event dates"),
    ("2019-07-25", "Lokogma area", S["dt_2019_photo"][0], "Daily Trust", "duplicate", "same event as Efab Estate, Lokogoma (25 Jul 2019)"),
    ("2019-07-25", "EFAB Estate Lokogoma", S["tvc_2019"][0], "TVC News", "duplicate", "same event and place as the Daily Trust row"),
    ("2019-07", "Lungi Army Barracks", S["tvc_2019"][0], "TVC News", "not geocodable",
     "no OSM or GRID3 entry for the barracks; a street of the same name is not evidence of its location"),
    ("2019-08-02", "Road heading towards Dantata bridge", S["blueprint_2019"][0], "Blueprint", "too vague", "road not named"),
    ("2020-07-25", "Angwan Tiv", S["thisday_2020"][0], "ThisDay", "not geocodable", "no OSM or GRID3 entry"),
    ("2020-07-25", "Dawaki", S["thisday_2020"][0], "ThisDay", "too vague",
     "two places named Dawaki in the FCT (Gwagwalada and Bwari); the article does not say which"),
    ("2020-07-25", "Giri-Gota", S["thisday_2020"][0], "ThisDay", "duplicate", "same as Giri"),
    ("2020-07-25", "Anguwar Paka Zuba", S["dt_2020_30"][0], "Daily Trust", "duplicate", "inside Zuba; Zuba row kept"),
    ("2020-07-25", "Abattoir / Anguwar Abattoir (Gwagwalada)", S["thisday_2020"][0], "ThisDay", "not geocodable",
     "the only GRID3 'Abattoir' is in Abaji; no Gwagwalada entry"),
    ("2020-07-25", "Bridge linking Ikwa, Yimi and other villages in Zuba", S["thisday_2020"][0], "ThisDay", "too vague", "bridge location not stated"),
    ("2020-07-28", "Anguwar T-Junction along Ikwa Road", S["dt_2020_agony"][0], "Daily Trust", "not geocodable", "no gazetteer entry"),
    ("2020-07-28", "Giri, Anguwar Dodo, Dagiri", S["dt_2020_agony"][0], "Daily Trust", "duplicate", "same places as the 25 Jul 2020 rows"),
    ("2020-07-25", "Gwagwalada-Abuja-Lokoja road", S["dt_2020_giri"][0], "Daily Trust", "too vague", "long highway; location not stated"),
    ("2020-07-27", "Gwagwalada area council", S["channels_2020_07"][0], "Channels TV", "duplicate", "same Giri event"),
    ("2021-09-12", "Light Gold Estate; Wisdom Estate", S["nlawyer_2021"][0], "TheNigeriaLawyer", "not geocodable", "no gazetteer entry"),
    ("2021-09-12", "Trademore Estate", S["channels_2021"][0] + " ; " + S["gazette_2021"][0], "Channels TV; Peoples Gazette",
     "duplicate", "same event as the Daily Trust row"),
    ("c. 2021-09-01", "Bridge linking Dafa, Tunga and Gwomani (Kwali)", "https://dailytrust.com/?p=989260", "Daily Trust", "too vague",
     "bridge location not stated; communities several km apart"),
    ("2020 (undated)", "Tungan Ashere, Tungan Wakili, Tsohon-Jiwa", S["icir_2021"][0], "The ICIR", "too vague", "'persistent flooding', no date"),
    ("2022-05-04", "Dogongada village; Apo-Dutse area", S["whistler_2022"][0], "The Whistler", "not geocodable", "no gazetteer entry"),
    ("2022", "Apo Dutsen Expressway; Carters Court, Apo; Ipent 5 road, Lokogoma; Nyanya phase 4 estate by Redeemed Church; "
     "Nnamdi Azikiwe expressway by Lugbe", S["thisday_2023_fema"][0], "ThisDay (FEMA)", "not geocodable",
     "no gazetteer entry, or a long road with no point given"),
    ("2023", "Abuja-Lokoja highway (second lane)", S["dt_2023_yangoji"][0], "Daily Trust", "too vague", "location not stated"),
    ("2023-06-23", "Trademore Estate", S["dt_2023_lecturer"][0], "Daily Trust", "duplicate", "same event as the ICIR row"),
    ("2023-07", "Clobek Estate; Wisdom Estate", S["dt_2026_eco"][0], "Daily Trust", "not geocodable", "no gazetteer entry"),
    ("2023-07", "Airport Road", S["dt_2026_eco"][0], "Daily Trust", "too vague", "road of more than 20 km; no point given"),
    ("2023 (undated)", "Shafi community", S["dt_2026_eco"][0], "Daily Trust", "not geocodable", "no area council given; no gazetteer entry"),
    ("2019-2023 (undated)", "20 communities listed as having reported floods", "https://www.icirnigeria.org/flood-series-mapping-out-areas-in-abuja-prone-to-flooding/",
     "The ICIR", "too vague", "list without event dates"),
    ("2025-04-09", "Apo, Jabi, Karmo, Chefuyi", "https://dailytrust.com/?p=1714023", "Daily Trust", "not a flood", "rainstorm (wind) damage"),
    ("2026-03-31", "Chukuku bridge, Kuje-Gwagwalada road", "https://allafrica.com/stories/202604010024.html", "Daily Trust (via AllAfrica)",
     "not a flood", "bridge collapse after a downpour; not reported as flooding"),
    ("2026-08-15", "Ebeano-Gudu road and bridge", S["legit_2026"][0], "Legit.ng", "duplicate",
     "same event; the only usable point is the Gudu District node, already the 'Delight Event Centre area, Gudu' row"),
    ("2026-08-15", "Wuse 2 (district); Gudu; Durumi; Gaduwa; Lokogoma", S["dt_2026_0817"][0], "Daily Trust", "duplicate",
     "district-level mentions covered by the more precise rows of the same event"),
    ("2026-08-15", "Maitama Extension", S["dt_2026_mansions"][0], "Daily Trust (via AllAfrica)", "not geocodable",
     "no gazetteer entry for the extension; the Maitama district point would be ~2 km off"),
    ("2026 (undated)", "Wuse, Utako, Gwarinpa, Nyanya, Karshi, Katampe, Mabushi, Asokoro, Galadimawa, Gudu, Gwagwalada, Kokosu",
     "https://dailytrust.com/?p=1946184", "Daily Trust (opinion column)", "too vague", "opinion column; no event dates"),
    ("2026-08/09", "Airport Road axis; Lokogoma District; Lugbe", "https://dailytrust.com/?p=1947881", "Daily Trust", "too vague",
     "'recent flooding', no date; places covered by dated rows"),
    ("2026-06 (background)", "Galadimawa slip road", S["dt_2026_0910"][0], "Daily Trust", "not a flood", "barricaded as a precaution"),
]

# Pages that refused automated access (HTTP 403/404) and were therefore NOT used
NOT_ACCESSIBLE = [
    ("https://www.vanguardngr.com/2024/06/flooding-two-feared-dead-in-early-monday-rain-in-abuja/", "Vanguard", 403),
    ("https://saharareporters.com/2024/06/24/popular-trademore-estate-abuja-hit-severe-flooding-homes-submerged-residents-stranded", "Sahara Reporters", 403),
    ("https://saharareporters.com/2024/07/05/floods-cut-over-10000-residents-nigerian-capital-abuja-amid-loss-lives-property", "Sahara Reporters", 403),
    ("https://saharareporters.com/2019/07/25/flood-sacks-abuja-residents-paralyses-commercial-activities", "Sahara Reporters", 403),
    ("https://saharareporters.com/2021/09/13/three-dead-cars-swept-away-flood-wrea%C4%B7s-havoc-abuja", "Sahara Reporters", 403),
    ("https://saharareporters.com/2023/06/23/communities-nigerias-capital-abuja-lament-flood-submerges-houses-cars-residents-forced", "Sahara Reporters", 403),
    ("", "Sahara Reporters", 403),  # URL removed (Phase 5): its slug named a victim; publisher kept, not accessible
    ("https://saharareporters.com/2026/08/17/flood-ravages-abuja-communities-despite-fcts-n2274billion-statutory-allocation", "Sahara Reporters", 403),
    ("https://saharareporters.com/2026/08/17/exclusive-kano-deputy-gov-ex-igs-homes-hit-flood-abuja-residents-blame-canal-blockage", "Sahara Reporters", 403),
    ("https://saharareporters.com/2026/09/02/abuja-residents-trapped-vehicles-submerged-flood-takes-over-lugbe-airport-road", "Sahara Reporters", 403),
    ("https://thecable.ng/?p=1027733", "TheCable", 403),
    ("https://www.thecable.ng/many-residents-trapped-as-flood-overruns-estate-in-abuja", "TheCable", 403),
    ("https://thecable.ng/flood-kills-five-submerges-bridge-in-abuja", "TheCable", 403),
    ("https://www.thecable.ng/?p=372501", "TheCable", 403),
    ("https://leadership.ng/residents-trapped-houses-cars-submerged-as-flood-takes-over-abuja-estate", "Leadership", 403),
    ("https://leadership.ng/updated-1-dies-4-rescued-as-flood-ravages-abuja-estate", "Leadership", 403),
    ("https://guardian.ng/news/nigeria/residents-trapped-as-flood-takes-over-lugbe-community-in-abuja/", "The Guardian (Nigeria)", 403),
    ("https://guardian.ng/?p=2909942", "The Guardian (Nigeria)", 403),
    ("https://guardian.ng/?p=2899792", "The Guardian (Nigeria)", 403),
    ("https://guardian.ng/?p=1530608", "The Guardian (Nigeria)", 403),
    ("https://guardian.ng/?p=391294", "The Guardian (Nigeria)", 403),
    ("https://guardian.ng/news/flood-destroys-worship-centres-farmlands-houses-in-kuje/amp", "The Guardian (Nigeria)", 403),
    ("https://reliefweb.int/report/nigeria/nigeria-floods-fema-abuja-nimet-noaa-cpc-floodlist-echo-daily-flash-16-september-2021", "ReliefWeb (ECHO Daily Flash)", 403),
    ("https://allafrica.com/stories/202507250644.html", "AllAfrica", 403),
    ("https://allafrica.com/stories/202406250189.html", "AllAfrica", 403),
    ("https://allafrica.com/stories/202406240388.html", "AllAfrica", 403),
    ("https://allafrica.com/stories/202406250446.html", "AllAfrica", 403),
    ("https://von.gov.ng/?p=268312", "Voice of Nigeria", 404),
]


# ---------------------------------------------------------------- geocoding
def gazetteers():
    osm = pd.concat([gpd.read_file(INTERIM / "places" / "osm_named_all_fct.gpkg"),
                     gpd.read_file(INTERIM / "places" / "osm_named_places_fct.gpkg")], ignore_index=True)
    osm = gpd.GeoDataFrame(osm.drop_duplicates("osm_id"), crs="EPSG:4326").to_crs(CRS_METRIC)
    s = gpd.read_file(INTERIM / "services" / "schools_grid3_fct.gpkg").to_crs(CRS_METRIC)
    h = gpd.read_file(INTERIM / "services" / "health_facilities_grid3_v4_fct.gpkg").to_crs(CRS_METRIC)
    fac = pd.concat([s.assign(fname=s["name"])[["fname", "geometry"]], h.assign(fname=h["facility_name"])[["fname", "geometry"]]],
                    ignore_index=True)
    roads = gpd.read_file(INTERIM / "roads" / "osm_roads_fct.gpkg").to_crs(CRS_METRIC)
    t = roads["tags"].map(ast.literal_eval)
    roads["name"] = t.map(lambda d: d.get("name") or "")
    roads["bridge"] = t.map(lambda d: d.get("bridge") or "")
    roads["highway"] = t.map(lambda d: d.get("highway"))
    return osm, gpd.GeoDataFrame(fac, crs=CRS_METRIC), roads


def robust_centroid(xy, max_m=1000.0):
    """Centroid of points after dropping those more than max_m from the coordinate-wise median."""
    xy = np.asarray(xy, float)
    med = np.median(xy, axis=0)
    keep = np.hypot(*(xy - med).T) <= max_m
    if not keep.any():
        keep[:] = True
    return xy[keep].mean(axis=0), int(keep.sum()), int(len(xy))


def osm_point(osm, name):
    m = osm[osm["name"] == name]
    if not len(m):
        raise KeyError(name)
    # prefer place nodes, then polygons
    m = m.assign(_o=(~m["kind"].fillna("").str.startswith("place=")).astype(int)).sort_values(["_o", "osm_type"])
    if len(m) > 1 and name in ("Berger", "Diamond"):
        m = m[m["kind"].fillna("").str.contains("bus_stop|bank")]
    g = m.geometry.iloc[0].representative_point()
    return g, f"OSM {m['osm_type'].iloc[0]} {m['osm_id'].iloc[0]} '{name}'"


def geocode(spec, osm, fac, roads, manual_xy):
    kind, _, arg = spec.partition(":")
    if spec == "manual":
        return Point(manual_xy), "manual", "Trademore pin as Phase 1b (property-listing GPS pin; OSM polygon misplaced)"
    if kind == "osm":
        p, note = osm_point(osm, arg)
        return p, "osm", note
    if kind == "grid3":
        names = arg.split("|")
        m = fac[fac["fname"].isin(names)]
        if not len(m):
            raise KeyError(arg)
        c, k, n = robust_centroid(np.c_[m.geometry.x, m.geometry.y])
        return Point(c), "grid3", f"centroid of {k} of {n} GRID3 facilities: {'; '.join(sorted(set(m['fname'])))}"
    if kind == "street":
        street, anchor = arg.split("@")
        a, _ = osm_point(osm, anchor)
        line = roads[roads["name"] == street].union_all()
        p = line.interpolate(line.project(a)) if line.geom_type == "LineString" else \
            min((g.interpolate(g.project(a)) for g in line.geoms), key=lambda q: q.distance(a))
        return p, "street", f"point on OSM '{street}' nearest OSM '{anchor}' ({p.distance(a):.0f} m away)"
    if kind == "mid":
        a, b = (osm_point(osm, x)[0] for x in arg.split("|"))
        return Point((a.x + b.x) / 2, (a.y + b.y) / 2), "mid", f"midpoint of OSM '{arg.split('|')[0]}' and '{arg.split('|')[1]}' ({a.distance(b):.0f} m apart)"
    if kind == "bridge":
        town, _ = osm_point(osm, arg)
        b = roads[(roads["bridge"] != "") & roads["highway"].isin(["trunk", "motorway", "primary"])]
        b = b.assign(d=b.distance(town)).sort_values("d").iloc[0]
        p = b.geometry.interpolate(0.5, normalized=True)
        return p, "osm_bridge", f"OSM {b['highway']} bridge nearest OSM '{arg}' town node ({b['d']:.0f} m), osm_id {b['osm_id']}"
    if kind == "fixed":
        x, y = (float(v) for v in arg.split(","))
        return Point(x, y), "osm", "street-level OSM point (Phase 4c); landmark withheld because it could identify a missing person"
    raise ValueError(spec)


def snap_to_crossing(p, roads, streams, grid=G30, max_m=SNAP_MAX_M, step=10.0):
    """Sensitivity geocode for a place named by a bridge / culvert / river crossing: the nearest point on an OSM bridge
    within max_m; failing that, the nearest point within max_m where an OSM road crosses a mapped stream cell."""
    b = roads[~roads["bridge"].isin(["", "no"])]
    d = b.distance(p)
    if len(d) and d.min() <= max_m:
        i = d.idxmin()
        g = b.geometry.loc[i]
        return g.interpolate(g.project(p)), f"nearest OSM bridge ({b.loc[i, 'highway']}, osm_id {b.loc[i, 'osm_id']}), {d.min():.0f} m"
    best = None
    for g in roads[roads.distance(p) <= max_m].geometry:
        for s in np.arange(0.0, g.length + step, step):
            q = g.interpolate(min(s, g.length))
            r, c = int((grid.ymax - q.y) // grid.res), int((q.x - grid.xmin) // grid.res)
            if 0 <= r < streams.shape[0] and 0 <= c < streams.shape[1] and streams[r, c] and q.distance(p) <= max_m:
                if best is None or q.distance(p) < best.distance(p):
                    best = q
    if best is not None:
        return best, f"nearest OSM road / mapped stream crossing, {best.distance(p):.0f} m"
    return p, "not snapped: no bridge or road-stream crossing within 1 km"


def tuning_points():
    t = pd.read_csv(PROCESSED / "sanity_check_places_v2.csv")
    g = gpd.GeoDataFrame(t, geometry=gpd.points_from_xy(t.lon, t.lat), crs=4326).to_crs(CRS_METRIC)
    return g[["place", "geometry"]]


def cleanup(ev):
    """Apply the Phase 4c rules: event ids (R1), merged / removed rows (R1-R3, R5), precision (R4); tag R6 / R7 rows."""
    ev = ev.copy()
    ev["event_id"] = ev["event_id"].replace(EVENT_ID_FIX)
    ev["status"], ev["merged_into"], ev["cleanup_rule"], ev["cleanup_note"] = "kept", np.nan, "", ""
    for rid, (keep, rule, note) in MERGED.items():
        i = ev.index[ev.row_id == rid][0]
        ev.loc[i, ["status", "cleanup_rule", "cleanup_note"]] = ["merged" if keep else "removed", rule, note]
        ev.loc[i, "merged_into"] = keep
    for rid, (prec, rule) in PRECISION_FIX.items():
        i = ev.index[ev.row_id == rid][0]
        ev.loc[i, ["precision", "cleanup_rule", "cleanup_note"]] = [prec, rule, "district-wide mention"]
    roundup = (ev.event_id == "E2026-08-15") & (ev.source_url == S["dt_2026_0910"][0]) & (ev.cleanup_rule == "")
    ev.loc[roundup, ["cleanup_rule", "cleanup_note"]] = ["R6", "Daily Trust 10 Sep: 'On August 16'"]
    ev.loc[(ev.event_id == "E2026-08-18") & (ev.cleanup_rule == ""), ["cleanup_rule", "cleanup_note"]] = \
        ["R7", "Vanguard 23 Aug: 'by 10pm last Tuesday'"]
    return ev


def build():
    osm, fac, roads = gazetteers()
    tp = tuning_points()
    manual = tp[tp["place"].str.startswith("Trademore")].geometry.iloc[0]
    councils = gpd.read_file(FCT_COUNCILS).to_crs(CRS_METRIC)
    wards = gpd.read_file(FCT_WARDS).to_crs(CRS_METRIC)
    fct = gpd.read_file(FCT_BOUNDARY).to_crs(CRS_METRIC).union_all()
    rows = []
    for i, (eid, date, dnote, place, prec, spec, src, quote, deaths, displaced, cause) in enumerate(E, start=1):
        p, method, note = geocode(spec, osm, fac, roads, (manual.x, manual.y))
        url, pub, pubdate = S[src]
        cn = councils[councils.contains(p)]
        wd = wards[wards.contains(p)]
        dist_t = tp.geometry.distance(p)
        target = "trademore" if spec == "manual" else spec.lower()
        named = [n for n in TUNING_NAMES if n in target]
        tuned = bool(named) or bool((dist_t <= TUNING_RADIUS_M).any())
        why = ("name: " + ", ".join(named)) if named else (f"within {dist_t.min():.0f} m of '{tp.place.iloc[int(dist_t.argmin())]}'" if tuned else "")
        ll = gpd.GeoSeries([p], crs=CRS_METRIC).to_crs(4326).iloc[0]
        rows.append({"row_id": i, "event_id": eid, "event_date": date, "date_note": dnote, "place_as_reported": place,
                     "area_council": cn["shapeName"].iloc[0].replace("Municipal Area Council", "AMAC") if len(cn) else "",
                     "ward": wd["ward"].iloc[0] if len(wd) else "", "precision": prec, "lat": round(ll.y, 6), "lon": round(ll.x, 6),
                     "x": round(p.x, 1), "y": round(p.y, 1), "geocode_method": method, "geocode_note": note,
                     "in_fct": bool(fct.contains(p)), "used_in_tuning": tuned, "tuning_reason": why,
                     "publisher": pub, "source_url": url, "published": pubdate, "accessed": ACCESSED, "quote": quote,
                     "quote_words": len(quote.split()), "deaths": deaths, "displaced_or_houses": displaced, "reported_cause": cause})
    ev = pd.DataFrame(rows)
    ev = cleanup(ev)
    streams = np.nan_to_num(read(INTERIM / "flood" / "streams_1km2.tif"), nan=0) > 0
    ev["x_snap"], ev["y_snap"], ev["snap_note"] = ev["x"], ev["y"], ""
    for rid in SNAP_ROWS:
        i = ev.index[ev.row_id == rid][0]
        q, note = snap_to_crossing(Point(ev.at[i, "x"], ev.at[i, "y"]), roads, streams)
        ev.loc[i, ["x_snap", "y_snap", "snap_note"]] = [round(q.x, 1), round(q.y, 1), note]
    ev.to_csv(PROCESSED / "flood_events.csv", index=False)
    rej = pd.DataFrame(R, columns=["event_date", "place_as_reported", "source_url", "publisher", "reason", "detail"])
    rej.to_csv(PROCESSED / "flood_events_rejected.csv", index=False)
    na = pd.DataFrame(NOT_ACCESSIBLE, columns=["url", "publisher", "http_status"]).assign(accessed=ACCESSED, used="no")
    na.to_csv(PROCESSED / "flood_sources_not_accessible.csv", index=False)
    k = kept_events(ev)
    print(len(ev), "rows read,", len(k), "kept,", k.event_id.nunique(), "events,", len(rej), "rejected,", len(na), "not accessible")
    return ev


if __name__ == "__main__":
    build()
