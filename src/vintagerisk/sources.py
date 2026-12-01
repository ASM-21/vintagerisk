"""Pinned upstream sources for vintagerisk.

Every byte this repo analyses is fetched at runtime from a pinned git commit and
verified against the sha256 recorded here. Nothing upstream is committed, so a
source that changes, moves, or relicenses cannot silently change a published
number: the hash check fails loudly instead.

Upstream repos here are *mirrors*. The originating publishers (Zillow Research,
Freddie Mac/FRED, S&P Dow Jones, US Census Bureau, Robert Shiller, BLS) are
recorded per source in ``provenance`` and reproduced in NOTICE.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import quote

RAW = "https://raw.githubusercontent.com/{repo}/{commit}/{path}"


@dataclass(frozen=True)
class Source:
    """One pinned upstream file."""

    key: str
    repo: str
    commit: str
    path: str
    sha256: str
    nbytes: int
    provenance: str
    license_note: str

    @property
    def url(self) -> str:
        return RAW.format(repo=self.repo, commit=self.commit, path=quote(self.path))

    @property
    def filename(self) -> str:
        return self.key + os.path.splitext(self.path)[1]


SOURCES: dict[str, Source] = {}


def _add(key, repo, commit, path, sha256, nbytes, provenance, license_note):
    SOURCES[key] = Source(key, repo, commit, path, sha256, nbytes, provenance, license_note)


_add(
    "zhvi_metro",
    "txrunn/zillow_market_analysis",
    "05150e9b914bd02b35204740e1f5264a40b014c9",
    "data/Metro_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    "53a4ba3edc020cbd79aeec2d8cd92e992f830e8aa24541359481efb7c110db7f",
    4107732,
    "Zillow Research (ZHVI / ZORI, metro level)",
    "Zillow public research data; free to use with attribution to Zillow",
)
_add(
    "zori_metro",
    "txrunn/zillow_market_analysis",
    "05150e9b914bd02b35204740e1f5264a40b014c9",
    "data/Metro_zori_uc_sfrcondomfr_sm_month.csv",
    "159e0e7082ef55114f73fab6d6e60a69bbb25510761d3021dee4e007577cdae5",
    796336,
    "Zillow Research (ZHVI / ZORI, metro level)",
    "Zillow public research data; free to use with attribution to Zillow",
)
_add(
    "zhvi_sfr",
    "msp99000/zestimate",
    "563eae5c9474460f3f6b0a0269f5e8b20f7a97ff",
    "data/zhvi_single_family.csv",
    "70b5569fc5b32b34fce0c83cd1cb65a2d899e44a3c95db0600ff8c23f6a5b36f",
    3989354,
    "Zillow Research (ZHVI / ZORI by home type)",
    "Zillow public research data; free to use with attribution to Zillow",
)
_add(
    "zhvi_condo",
    "msp99000/zestimate",
    "563eae5c9474460f3f6b0a0269f5e8b20f7a97ff",
    "data/zhvi_condo.csv",
    "2c9a658fa004ee71025a78fe44f8ba3abcb33b6809bfd2812a48b440bad951b2",
    2246083,
    "Zillow Research (ZHVI / ZORI by home type)",
    "Zillow public research data; free to use with attribution to Zillow",
)
_add(
    "zori_sfr",
    "msp99000/zestimate",
    "563eae5c9474460f3f6b0a0269f5e8b20f7a97ff",
    "data/zori_single_family.csv",
    "897686236ebab57030947ca39e435a424e46b3c1afddcdff8df7a96eb00c160e",
    569178,
    "Zillow Research (ZHVI / ZORI by home type)",
    "Zillow public research data; free to use with attribution to Zillow",
)
_add(
    "mortgage30us",
    "Samineni-Jayaprakash/US-HOME-PRICES-DATA-SCIENCE",
    "8a68a9653c413531bc580ba57f0d96e589ed5b2f",
    "data/MORTGAGE30US.csv",
    "b60d6ac07e308777b45549559683f105b032e12cb4344b4965d3a773c10fd2b1",
    7428,
    "Freddie Mac PMMS via FRED (MORTGAGE30US)",
    "Freddie Mac / FRED; citation required",
)
_add(
    "shiller",
    "datasets/s-and-p-500",
    "6dd5b39e29b08ee94e1ba708634563f35c834889",
    "data/data.csv",
    "c46d7d5b379c681a7cad842821ea2cab8c58e8c0702d1319a9d09df5ab118876",
    123749,
    "Robert Shiller long-run US market data",
    "Public domain / ODC-PDDL via datasets.io",
)
_add(
    "cpi_us",
    "datasets/cpi-us",
    "5e5716716d0bbb12f543ef7524b75c456425321f",
    "data/cpiai.csv",
    "1396832ac2ea0ee7668b6316244e33d7a123abc163c467fd04cd98eaebd85b81",
    29378,
    "US BLS CPI-U via datasets.io",
    "Public domain / ODC-PDDL",
)
_add(
    "cs_national",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/CSUSHPINSA.csv",
    "723e32b0d36855ae3440280c756b9b3bff81ad876db743ed3eee9eb05c00d506",
    7853,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_ATXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/ATXRNSA.csv",
    "8a4402cd8de417bc6d03a5bcf354ec6ad6fcb781d72da865fe66d830617b7646",
    7814,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_BOXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/BOXRNSA.csv",
    "ebba0ab3f81a88c029a959119d2f826d48ab996324158b8f5dd7b20545306482",
    8796,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_CHXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/CHXRNSA.csv",
    "77ab9042bd18191e2ba5ef0e3f53604096003b0d1bfe76ea2205bbbfbe62538f",
    8801,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_DAXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/DAXRNSA.csv",
    "14788fc3f4639cb142c5b1482dfbfbddc7fb13c93a0eba49c3a3115f07e56711",
    5143,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_DNXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/DNXRNSA.csv",
    "ec97fa7e4a3aa64847a77af8d95e3124057bf2ccfe5599d25162a41a1469c767",
    8882,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_LVXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/LVXRNSA.csv",
    "68b2adc1ee250728f83327972491e54ea692fb3c41385680418724e7945f9535",
    8744,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_LXXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/LXXRNSA.csv",
    "d3ae224e226f04fbd3043312f32fcd46d1266d57def8b95dfd7fc35f489fbd19",
    8707,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_MIXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/MIXRNSA.csv",
    "7b3f8cadafb8782d572e65679678d1f41bcd8073eb61565913d53104f3ff3cc5",
    10443,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_MNXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/MNXRNSA.csv",
    "5bb4948c5783ba0984a9a123a0857c50d115b6cd2f56715e771e06bab399f7df",
    8302,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_NYXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/NYXRNSA.csv",
    "eeccb12bd91a8be210fa9ac3c9120850dfbcccba3bacfd1a3dc3c24a88323d3b",
    8837,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_PHXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/PHXRNSA.csv",
    "89514f54e2e4065f6dff1d4f543022eee38ace9ae516fd22edafbaaa4dcda016",
    8347,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_SDXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/SDXRNSA.csv",
    "1cc85cd024661a603ae3c8596cfbf385fa00b45c9ea0fdc33c524148469e497c",
    8775,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_SEXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/SEXRNSA.csv",
    "55aa62193572a439d2e314592e37a3f758f1c176358fa1f4d0624417f509eaa2",
    8029,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_SFXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/SFXRNSA.csv",
    "a4fab682fcefe828f788758229911164c83c3af5ce6d33630aedac6ad212a275",
    8884,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "cs_WDXRNSA",
    "Corrnado/Case-Shiller",
    "b8738a4d68544cc61a9285fddd244e5bc49b07f2",
    "Data Set/WDXRNSA.csv",
    "cfa8b1bd72ceee7669ae4f7730b020aab454d4c1715c1214eb9c63d2aaf8476e",
    8762,
    "S&P CoreLogic Case-Shiller via FRED",
    "S&P Dow Jones Indices; copyrighted, citation required, not redistributed",
)
_add(
    "permits_2013",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2013.txt",
    "b9d0aecc6d95794a54795f4a5e45cbdf92409b73692f784e5f2a20ef14199b76",
    36872,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2014",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2014.txt",
    "25f9e15f8f1a360bd4a0d363710ea19bcba3682c9c7fcf485d911ddecbbed5e8",
    38138,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2015",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2015.txt",
    "169b2a95a3156e846916b3b266dc81cd8598fa1433746dcc92b7c35fd0623598",
    38138,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2016",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2016.txt",
    "104a326e388cdf4543ff530a7b58f59cc06a121c10a172e5b38d306f7871a2fd",
    38230,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2017",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2017.txt",
    "2068fd1c2bf606c42e0e9ecd120521594d41935fcf38597d89b8d98e51955ea8",
    37810,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2018",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2018.txt",
    "eff0e170275b57f57d75a109a16b259d03593b8860cb8e446d5c2aa18b14786d",
    37723,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2019",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2019.xls",
    "9be2889f335215f935c513440a182e7e13c257481f5c2c514a90dc8661e3f0fe",
    135168,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2020",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2020.xls",
    "aff32caecb472f2162e570646ad08ee5bcb8b39bd98ff51e73fcdbaa8116e52f",
    134656,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2021",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2021.xls",
    "92affe0eb323eff42aa2be095147514bbde81e5f670759b2524a2e7acce225bc",
    67112,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2022",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2022.xls",
    "94fa8cd24cc915660c16e35b86c1eb2d275c02e2a0e4a70499d37aff419f9328",
    171520,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2023",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2023.xls",
    "0d79e3e36624175ce267a4b55070f8318752439cd65fbcd0576eab65a02e3fc2",
    163840,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "permits_2024",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/housing_2024.xls",
    "5802164ebd11e1e92b7df8da24e1aeec996f3f34b21852ecf7bff28961553c2c",
    291840,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "pop_2020_2024",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/population_estimate_2020-2024.csv",
    "aa2cb6cbb4e7687b5cdc691bb4496a191d1cf2bc5985e5abf5eb1d61cf6aa9ae",
    550145,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)
_add(
    "pop_2010_2020",
    "OsiristheeDev/Major-Metros-Housing-Analysis",
    "9637c7f1774500f758a5a371d82ed671e2bb043e",
    "housing_data/pop_data_2010-2020.xlsx",
    "082ba0b8123c6fed2c187f35864c8ed213527275ffc3f5198d7fa1d55f896462",
    25989,
    "US Census Bureau Building Permits Survey + Population Estimates",
    "US Government work; public domain",
)

_add(
    "fmr_2005",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2005-FMR.csv",
    "97db90c0c5405674e3cf430a44b1be73add78f13f7c0098dd0a35c9d8888e8f3",
    295677,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2006",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2006-FMR.csv",
    "29ef6ed9bc510c5b83ee4be0e5e030ad4d0c4a48ae7edefc4e0fc40175596c0c",
    632364,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2007",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2007-FMR.csv",
    "9322292ed6059bcd2104e0a86211d6435c9144e4ffe49d7e2f60521b6d1fea9e",
    632888,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2008",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2008-FMR.csv",
    "5deb9092f0bb46470800c1d31addd4aa3077ee515e85f7234a6ab86f898651b4",
    633811,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2009",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2009-FMR.csv",
    "32c044e5ba00e894541ca28d6334a1e4371a54a396f0acef7a0959f6ce6306ac",
    634303,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2010",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2010-FMR.csv",
    "cc5ec1dd6638dabec20199caef5783689df9b279a9df170a96c29f5116f3ab32",
    723670,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2011",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2011-FMR.csv",
    "6c911d31d418e337b3fef13424930f90e349d55ce1ae49b782a7c3e77fbc87ba",
    723640,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2012",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2012-FMR.csv",
    "9556ebd372cdec3d4bb80f3e8ba0b48d0809fbbf1f9de84ec8f5954301c0b649",
    635081,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2013",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2013-FMR.csv",
    "43d3ce6a7745376171fbe97e74e65f250e0802dc0e11dbf65ac7484b1dd7691a",
    689234,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2014",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2014-FMR.csv",
    "53f9cc06a14fc87dede2d0ae26d39c23d2010e94da22f40e89c151a5fea97ef9",
    689206,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "fmr_2015",
    "dwdii/HudFmrDataAnalyzer",
    "dee5c05f9b03a9c6e59c34eded7ccc2886eb0a5b",
    "Project/Data/2015-FMR.csv",
    "b36de4789c0d653f56da56c2ca130db653c2f69bd89eeb9a33d0b1a3baee7ee0",
    690062,
    "US HUD Fair Market Rents (40th percentile), county level",
    "US Government work; public domain",
)

_add(
    "wrluri",
    "Asyed723/Zoning-and-Rent-Burdens",
    "fa44ad7fd85064b1df6d6a658f74dbe90c1ab9ab",
    "data/wrluri.dta",
    "049fdd0f9b142be1bd6a46de62439ed3d3cf545d257f371e89feab1adc043db0",
    6731396,
    "Wharton Residential Land Use Regulatory Index (WRLURI 2018), Gyourko/Hartley/Krimmel",
    "Academic dataset, free for research use with citation to Gyourko, Hartley & Krimmel (2021)",
)

_add(
    "acs_burden",
    "Asyed723/Zoning-and-Rent-Burdens",
    "fa44ad7fd85064b1df6d6a658f74dbe90c1ab9ab",
    "data/burden_clean.csv",
    "b0e38c4aa07891e252fc461f49b62df09b6a6e3ba5d81e2b0360959e957ec266",
    76471,
    "US Census Bureau ACS 5-year metro median gross rent and median household income (vintage ~2019)",
    "US Government work; public domain",
)

_add(
    "qcew_2000",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2000.csv",
    "e0138450328d94dbec1078d318086768d34c0684e9fa135d787da025c2b1204f",
    664287,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2001",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2001.csv",
    "efdea8c9c0e3526eb26f4779d91b93caf80e809916393c8e5ad7ff0550f216b5",
    609692,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2002",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2002.csv",
    "2782e20bfdcb179b18f13a000a8b58d29433287f4b3dc304c316528e30c48678",
    788583,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2003",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2003.csv",
    "2e3a803ae4edb99cf19b0a9c758e850e6422be25d97c86ba249c2cb5c3c89944",
    788426,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2004",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2004.csv",
    "517a327f07a6e268930d1e0c70685205d81132bf1d22bbb3e77babbd701bc360",
    787526,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2005",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2005.csv",
    "205bcbc6b47456890f22cb55dd1931c09a886a0d5464c878e15f1ab7b0904066",
    787912,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2006",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2006.csv",
    "0cc0165cd80cb9454b0058e33436542e65a4ba33b5a0021231d8bf9ddf65d779",
    789728,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2007",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2007.csv",
    "60e52e703503d17bed27b99e8a3aff6f91e119998d172e8d6c79aa9a0f616f78",
    793811,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2008",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2008.csv",
    "bc947d3a1d5f68be5d2c5105c8561bb3584ac1854c15ea05e5279377c68d116e",
    797388,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2009",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2009.csv",
    "082f5b0026401af0f94dd648ca03c447b49befc9994e2e31421a0bed74472d71",
    813827,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2010",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2010.csv",
    "e49231d99b22bd229b4555fba7213a046176a00fec809d362e81f5084f84b8f8",
    795937,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2011",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2011.csv",
    "c28a978242487651f90d7149ce133441567bb093a57f70f83898ddf5b00e9bed",
    792322,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2012",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2012.csv",
    "debf8fa53f2b49b88c6543edae17d9a84fb1df7f7835a31e53e24a610a237cc1",
    789794,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2013",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2013.csv",
    "934271d24bf6419d9c3404809031a82c1473d285692e9c19ec305b8658c4dcc8",
    795697,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2014",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2014.csv",
    "f8253c6438c10b4b89af9828db69d7e6604b0cb46d9a45f784393049299516d1",
    799766,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2015",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2015.csv",
    "f251321ee73f5bbf594e532e19ae894d47d43e96bc50d09fb340ce87e857191b",
    804064,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2016",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2016.csv",
    "d6f2849b2def383540d4e60eb9063c3a60718ab3acc262ae282aa383ff0e4dc6",
    804434,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2017",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2017.csv",
    "459c732669ae92cf2683f1137b841aec3dca869855e3ca12598f08d20dad4cf4",
    801444,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2018",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2018.csv",
    "2d473f371a98e749d8018e1e151e091c9cd982fdb023c243ae856fb2f6102062",
    801311,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2019",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2019.csv",
    "aad5027a1c2ef8b6585289a8e162824d753b43a6729103d37a01c0e8d1511455",
    799363,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2020",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2020.csv",
    "81971e7dc6cb6f1c5bab22ffe942d1abef8053ee5459b4b0cdda5bee04126857",
    817700,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "qcew_2021",
    "jiaz-usafacts/wages",
    "7dc823ae5c6d292ec25b7c7df048e926df75c731",
    "annual_wages/annual2021.csv",
    "b9b11ea3629ba990674c42de288826850407a3e26f928331ed48f5a297dc5723",
    1602759,
    "US BLS Quarterly Census of Employment and Wages, county annual averages",
    "US Government work; public domain",
)

_add(
    "jst_r4",
    "Herold1989/MacroHistoryProjects",
    "fa5527146dc602f4bb87a83890b65a898faeebf9",
    "JSTdatasetR4.xlsx",
    "477adca111dcd8f8ac782e255a8d74b99f527612452b330e3993de5619759868",
    1191256,
    "Jorda-Schularick-Taylor Macrohistory Database R4 (17 countries, 1870-2016)",
    "CC BY-NC-SA 4.0: NON-COMMERCIAL and ShareAlike, unlike every other source here. Not redistributed and excluded from exports; cite Jorda, Schularick & Taylor (2017).",
)


# ACS 1-year metro series, 2009-2023. Two tables pulled by CBSA for every 1-year
# vintage (2020 was never released as a standard 1-year product, so it is
# absent upstream rather than dropped here). These are the first reachable
# metro series that vary over BOTH metro and year for rent and for household
# income, which is what tracks 8 and 10 needed and the 5-year snapshot above
# could not give.
_add(
    "acs1_gross_rent",
    "masayakoga5-sketch/STA9750-2025-FALL",
    "0506c01fb1c2eec1c8fd425a89d8c8ff32283bd8",
    "data/mp02/B25064_001_cbsa_2009_2023.csv",
    "516556406581598696046df85ecfe4aff3c1fc004bdc5be3aa1388cb91222819",
    339783,
    "US Census Bureau ACS 1-year, table B25064 (median gross rent), CBSA, 2009-2023",
    "US Government work; public domain",
)
_add(
    "acs1_household_income",
    "masayakoga5-sketch/STA9750-2025-FALL",
    "0506c01fb1c2eec1c8fd425a89d8c8ff32283bd8",
    "data/mp02/B19013_001_cbsa_2009_2023.csv",
    "1a7d8300696d0adec7c394d50b40502e96f9b05df6a6cc1ac7e8c2cb895b0140",
    352832,
    "US Census Bureau ACS 1-year, table B19013 (median household income), CBSA, 2009-2023",
    "US Government work; public domain",
)


#: Case-Shiller tiered-city index code -> the Zillow metro RegionName it is
#: compared against in track 7. These are the only 15 metros with a genuinely
#: independent published price index over the ZHVI window.
CASE_SHILLER_METROS = {
    "cs_ATXRNSA": "Atlanta, GA",
    "cs_BOXRNSA": "Boston, MA",
    "cs_CHXRNSA": "Chicago, IL",
    "cs_DAXRNSA": "Dallas, TX",
    "cs_DNXRNSA": "Denver, CO",
    "cs_LVXRNSA": "Las Vegas, NV",
    "cs_LXXRNSA": "Los Angeles, CA",
    "cs_MIXRNSA": "Miami, FL",
    "cs_MNXRNSA": "Minneapolis, MN",
    "cs_NYXRNSA": "New York, NY",
    "cs_PHXRNSA": "Phoenix, AZ",
    "cs_SDXRNSA": "San Diego, CA",
    "cs_SEXRNSA": "Seattle, WA",
    "cs_SFXRNSA": "San Francisco, CA",
    "cs_WDXRNSA": "Washington, DC",
}

#: Census Building Permits Survey annual metro tables available upstream.
PERMIT_YEARS = tuple(range(2013, 2025))

#: HUD Fair Market Rent vintages available upstream. FMR is an ADMINISTRATIVE
#: 40th-percentile rent estimate, not a market rent index; it is used only to
#: extend the rent record back before ZORI begins, and never pooled with ZORI.
FMR_YEARS = tuple(range(2005, 2016))

#: QCEW county annual vintages available upstream. This is the only reachable
#: series giving local income that varies over BOTH metro and year, which is
#: what tracks 9 and 10 need and what the ACS cross-section could not supply.
QCEW_YEARS = tuple(range(2000, 2022))

#: JST countries with a usable rental-yield series. The database covers 17, but
#: Ireland has no yield, so the price-to-rent work runs on 16.
JST_MIN_YEAR = 1870

#: ACS 1-year vintages present upstream. 2020 is missing by design: the Census
#: Bureau released only experimental 2020 1-year estimates, so a gap year sits
#: between 2019 and 2021 and is bridged explicitly wherever a track needs it.
ACS1_YEARS = tuple(y for y in range(2009, 2024) if y != 2020)
