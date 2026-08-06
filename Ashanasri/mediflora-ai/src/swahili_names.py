"""Tanzanian Swahili names and symptom keywords for conditions and herbs.

Used to build bilingual "router" chunks in the FAISS index (so Swahili and
English queries land on the same pages) and to show local herb names in
doctor answers.
"""

# condition slug -> Swahili names / symptom phrases patients actually use
CONDITION_SW: dict[str, str] = {
    "acne": "chunusi, vipele usoni, sura kujaa chunusi",
    "allergies": "aleji, mzio, mwili kuwashwa, kupiga chafya",
    "angina": "maumivu ya kifua ya moyo, kifua kubana",
    "anxiety": "wasiwasi, wahaka, hofu, moyo kwenda mbio",
    "arthritis": "baridi yabisi, maumivu ya viungo, viungo kuvimba, yabisi kavu",
    "asthma": "pumu, kubanwa na pumzi, kupumua kwa shida",
    "attention-deficit-hyperactivity-disorder-adhd": "utundu kupita kiasi, tatizo la umakini kwa watoto",
    "brain-fog-and-memory-loss": "kusahau sahau, akili kuchoka, kupoteza kumbukumbu",
    "breastfeeding": "kunyonyesha, maziwa ya mama kupungua",
    "broken-bones": "mfupa kuvunjika, kuvunjika mifupa",
    "bronchitis": "mkamba, kikohozi cha kifua, kifua kubana na kukohoa makohozi",
    "burnout": "uchovu wa akili na mwili, kuchoka kupita kiasi",
    "candida": "fangasi, ugonjwa wa fangasi",
    "cardiovascular-health": "afya ya moyo, moyo na mishipa ya damu",
    "chronic-obstructive-pulmonary-disease-copd": "ugonjwa sugu wa mapafu, kushindwa kupumua",
    "cold-and-flu": "mafua, homa ya mafua, kupiga chafya, kamasi, koo kuwasha",
    "cold-sores": "vidonda vya midomo, malengelenge ya midomo",
    "constipation": "kufunga choo, choo kigumu, kuvimbiwa, kushindwa kupata choo",
    "cough": "kikohozi, kukohoa, kikohozi kikavu, kikohozi cha makohozi",
    "crohns-disease": "ugonjwa sugu wa utumbo, tumbo kuuma kwa muda mrefu",
    "depression": "sonona, huzuni kubwa, kukata tamaa, msongo mkubwa",
    "diarrhoea": "kuhara, kuharisha, choo cha maji, kuendesha, tumbo kuendesha",
    "digestive-health": "afya ya tumbo, mmeng'enyo wa chakula, tumbo kujaa gesi",
    "dysmenorrhoea": "maumivu ya hedhi, maumivu ya siku za mwezi, tumbo la hedhi kuuma",
    "eczema": "ukurutu, ngozi kuwasha, upele, ngozi kukauka na kuwasha",
    "ejaculatory-and-erectile-dysfunction": "upungufu wa nguvu za kiume, nguvu za kiume, kushindwa tendo la ndoa",
    "elderly-health": "afya ya wazee, uzee",
    "endometriosis": "maumivu makali ya hedhi na nyonga, endometriosisi",
    "eye-health": "afya ya macho, macho kuwasha, kuona ukungu",
    "fatigue": "uchovu, kuchoka mwili, mwili kulegea, kukosa nguvu",
    "female-infertility": "ugumba wa mwanamke, kushindwa kupata mtoto, utasa",
    "fibromyalgia": "maumivu ya misuli mwili mzima, mwili kuuma wote",
    "gastritis": "gastritis, tumbo kuuma baada ya kula, kiungulia, asidi tumboni",
    "hayfever": "mzio wa vumbi na chavua, mafua ya mzio, kupiga chafya mfululizo",
    "headaches": "maumivu ya kichwa, kichwa kuuma, kichwa kizito",
    "high-blood-pressure": "presha, presha ya kupanda, shinikizo la damu la juu, BP kupanda",
    "high-cholesterol": "lehemu nyingi mwilini, kolesteroli, mafuta mengi mwilini",
    "hormonal-health-stress-and-immunity": "matatizo ya homoni, homoni kubadilika",
    "immunity": "kinga ya mwili, kinga dhaifu, kuugua mara kwa mara",
    "insomnia": "kukosa usingizi, kushindwa kulala, usingizi kukatika",
    "kidney-stones": "mawe kwenye figo, maumivu ya figo",
    "low-blood-pressure": "presha ya kushuka, shinikizo la damu la chini, kizunguzungu cha presha",
    "lyme-disease": "ugonjwa wa kupe, homa ya kupe",
    "male-infertility": "ugumba wa mwanaume, mbegu za kiume chache",
    "menopause": "kukoma hedhi, ukomo wa hedhi, joto la mwili la ghafla",
    "metabolic-syndrome": "kisukari na unene, matatizo ya kimetaboliki",
    "migraine": "kipandauso, kichwa kuuma upande mmoja, maumivu makali ya kichwa",
    "musculoskeletal-health": "misuli na mifupa, maumivu ya mgongo na viungo",
    "nervous-system-health": "mfumo wa fahamu, neva",
    "osteoporosis": "mifupa kupungua nguvu, mifupa laini, mifupa kuvunjika kirahisi",
    "overactive-thyroid": "tezi ya shingo kufanya kazi kupita kiasi, tezi",
    "parkinsons-disease": "ugonjwa wa kutetemeka, mikono kutetemeka",
    "peptic-ulcers": "vidonda vya tumbo, tumbo kuuma na kiungulia, ulcers",
    "polycystic-ovarian-syndrome-pcos": "PCOS, uvimbe kwenye mfuko wa mayai, hedhi kutokuja sawa",
    "premenstrual-syndrome-pms": "dalili kabla ya hedhi, PMS, hasira na maumivu kabla ya siku",
    "prostate-enlargement-benign-prostatic-hyperplasia": "tezi dume kuvimba, kwenda haja ndogo mara kwa mara usiku",
    "prostate-health": "afya ya tezi dume, tezi dume",
    "psoriasis": "ngozi ya magamba, ngozi kukauka magamba meupe",
    "respiratory-health": "afya ya kupumua, mapafu, mfumo wa hewa",
    "sciatica": "maumivu ya mgongo yanayoshuka mguuni, neva ya mgongo kubanwa",
    "sinusitis": "tatizo la sinus, pua kuziba, uso kuuma na pua kujaa",
    "social-anxiety": "aibu kupita kiasi, wasiwasi wa kijamii, hofu ya watu",
    "stress": "msongo wa mawazo, mawazo mengi, presha ya maisha, stress",
    "surgical-recovery": "kupona baada ya upasuaji, kidonda cha upasuaji kupona",
    "ulcerative-colitis": "ugonjwa wa utumbo mpana, kuhara damu sugu",
    "underactive-thyroid": "tezi kufanya kazi chini ya kiwango, uchovu na kunenepa",
    "urinary-tract-infections": "UTI, maambukizi ya njia ya mkojo, kuungua wakati wa kukojoa, kukojoa mara kwa mara",
    "vaginal-microbiome": "afya ya uke, uke kutoa harufu, uchafu ukeni",
    "vaginal-thrush": "fangasi za ukeni, kuwashwa ukeni, uchafu mweupe ukeni",
}

# herb slug -> Swahili / common Tanzanian market name(s)
HERB_SW: dict[str, str] = {
    "aloe-vera": "mshubiri, aloe vera, jani la udhaifu",
    "basil": "mrehani, kivumbasi",
    "bitter-melon": "karela, tango pori",
    "black-pepper": "pilipili manga",
    "black-seed": "habba sauda, chembe nyeusi, mbegu nyeusi",
    "cannabis": "bangi (kwa matibabu tu, si halali Tanzania)",
    "cardamom": "iliki, hiliki",
    "castor": "mbarika, nyonyo, mafuta ya nyonyo",
    "chilli-peppers": "pilipili kali, pilipili mbuzi",
    "cinnamon": "mdalasini",
    "clove": "karafuu",
    "coconut-virgin-coconut-oil": "nazi, mafuta ya nazi",
    "coriander": "giligilani, dania",
    "cumin": "jira, bizari nyembamba",
    "eucalyptus": "mkaratusi, majani ya mkaratusi",
    "fennel": "shamari",
    "fenugreek": "uwatu",
    "garlic": "kitunguu saumu, kitunguu swaumu, thaumu",
    "ginger": "tangawizi",
    "green-tea": "chai ya kijani",
    "hibiscus": "choya, rosela, ua la choya",
    "lemon": "limao, ndimu",
    "lemongrass": "mchaichai",
    "lemon-balm": "zeri ya limao",
    "mint": "nanaa, mnanaa",
    "mustard-seed": "haradali",
    "neem": "mwarobaini, muarobaini",
    "nutmeg": "kungumanga",
    "olive-leaf": "majani ya mzeituni",
    "pomegranate": "komamanga",
    "rose": "waridi",
    "rosemary": "rosmari",
    "saffron": "zafarani",
    "senna": "sanamaki",
    "sesame": "ufuta",
    "tulsi": "kivumbasi, tulsi",
    "turmeric": "manjano, binzari manjano",
}


# Herbs that are cheap and easy to find anywhere in Tanzania (markets, shops,
# gardens). These are prioritised in recommendations so the doctor suggests
# things a Tanzanian can actually get, and each carries where-to-find guidance.
TANZANIA_COMMON: dict[str, str] = {
    "ginger": "Inapatikana kwa urahisi sokoni na madukani kote Tanzania (tangawizi mbichi au unga).",
    "garlic": "Inapatikana kwa urahisi sokoni na madukani kote Tanzania.",
    "turmeric": "Inapatikana sokoni na madukani (bizari ya manjano).",
    "lemon": "Inapatikana kwa urahisi sokoni na madukani; hupandwa majumbani.",
    "lemongrass": "Hupandwa majumbani na inapatikana sokoni (mchaichai).",
    "hibiscus": "Inapatikana sokoni na madukani (maua ya choya/rosela).",
    "neem": "Mti wa mwarobaini upo maeneo mengi ya Tanzania; majani/magome hupatikana kwa waganga wa tiba asili.",
    "aloe-vera": "Mshubiri hupandwa majumbani na hupatikana kwa urahisi.",
    "chilli-peppers": "Inapatikana kila mahali sokoni na madukani (pilipili).",
    "cinnamon": "Inapatikana madukani na sokoni (mdalasini).",
    "clove": "Inapatikana kwa wingi Tanzania hasa Zanzibar (karafuu).",
    "cardamom": "Inapatikana madukani na sokoni (iliki).",
    "fennel": "Inapatikana madukani (shamari).",
    "fenugreek": "Inapatikana madukani ya viungo (uwatu).",
    "basil": "Hupandwa majumbani (mrehani).",
    "mint": "Hupandwa majumbani na hupatikana sokoni (nanaa).",
    "coriander": "Inapatikana sokoni (giligilani/dania).",
    "cumin": "Inapatikana madukani ya viungo (jira/bizari).",
    "black-seed": "Inapatikana madukani ya viungo (habba sauda/mbegu nyeusi).",
    "sesame": "Inapatikana sokoni na madukani (ufuta).",
    "nutmeg": "Inapatikana madukani (kungumanga).",
    "pomegranate": "Inapatikana sokoni (komamanga).",
    "castor": "Mbarika hupatikana maeneo mengi ya vijijini na kwa waganga wa tiba asili.",
    "coconut-virgin-coconut-oil": "Nazi na mafuta ya nazi hupatikana kwa urahisi kote Tanzania.",
    "mustard-seed": "Inapatikana madukani ya viungo (haradali).",
    "senna": "Inapatikana madukani ya dawa za asili (sanamaki).",
    "tulsi": "Hupandwa majumbani (kivumbasi/tulsi).",
    "ginger-root": "Inapatikana kwa urahisi sokoni (tangawizi).",
    "olive-leaf": "Majani ya mzeituni hupatikana madukani makubwa na dawa za asili.",
    "papaya": "Mpapai hupandwa majumbani; majani na mbegu hupatikana kwa urahisi.",
}

GENERIC_TZ_AVAILABILITY = (
    "Muulize mganga wa tiba asili mwenye sifa au vibarua vya mitishamba katika "
    "masoko makubwa kama Kariakoo (Dar es Salaam) au masoko ya mji wako."
)


# For common complaints, these cheap Tanzania-available herbs (all present in
# the herbalreality dataset with images + real dosage) are offered as first-line
# candidates so the doctor recommends something a Tanzanian can actually get.
# keyword (appears in the English retrieval query) -> herbalreality slugs
TZ_FIRST_HERBS: dict[str, tuple[str, ...]] = {
    "cough": ("garlic", "thyme", "clove", "liquorice", "ginger"),
    "cold": ("lemon", "garlic", "tulsi", "clove", "ginger"),
    "flu": ("garlic", "lemon", "tulsi", "ginger"),
    "influenza": ("garlic", "lemon", "tulsi", "ginger"),
    "sore throat": ("sage", "clove", "lemon", "liquorice", "ginger"),
    "respiratory": ("thyme", "tulsi", "garlic", "ginger"),
    "bronchitis": ("thyme", "garlic", "liquorice", "ginger"),
    "sinus": ("garlic", "eucalyptus", "ginger"),
    "fever": ("neem", "lemon", "tulsi", "ginger"),
    "malaria": ("neem", "ginger"),
    "nausea": ("mint", "lemon", "ginger"),
    "vomit": ("mint", "ginger"),
    "indigestion": ("fennel", "mint", "cardamom", "ginger"),
    "digest": ("fennel", "mint", "cardamom", "ginger"),
    "stomach": ("mint", "fennel", "ginger"),
    "bloating": ("fennel", "mint", "cardamom", "ginger"),
    "gastritis": ("liquorice", "fennel", "mint"),
    "constipation": ("senna", "psyllium", "fennel"),
    "diarrhoea": ("pomegranate",),
    "diarrhea": ("pomegranate",),
    "headache": ("ginger", "mint"),
    "migraine": ("ginger", "feverfew"),
    "stress": ("tulsi", "lemongrass", "lemon-balm"),
    "anxiety": ("tulsi", "lemongrass", "lemon-balm", "chamomile"),
    "insomnia": ("lemongrass", "lemon-balm", "chamomile", "lavender"),
    "sleep": ("lemongrass", "lemon-balm", "chamomile"),
    "acne": ("neem", "turmeric", "aloe-vera"),
    "eczema": ("neem", "aloe-vera", "turmeric"),
    "skin": ("neem", "aloe-vera", "turmeric"),
    "rash": ("neem", "aloe-vera"),
    "wound": ("turmeric", "aloe-vera", "neem", "garlic"),
    "itch": ("neem", "aloe-vera"),
    "fungal": ("neem", "garlic", "turmeric"),
    "high blood pressure": ("garlic", "hibiscus"),
    "hypertension": ("garlic", "hibiscus"),
    "cholesterol": ("garlic", "turmeric"),
    "diabetes": ("bitter-melon", "neem", "fenugreek"),
    "blood sugar": ("bitter-melon", "fenugreek"),
    "toothache": ("clove",),
    "dental": ("clove",),
    "gum": ("clove", "sage"),
    "joint": ("turmeric", "ginger"),
    "arthritis": ("turmeric", "ginger"),
    "inflammation": ("turmeric", "ginger"),
    "menstrual": ("ginger", "cinnamon", "fennel"),
    "urinary": ("corn-silk",),
    "immune": ("garlic", "ginger", "tulsi", "turmeric"),
}


def tanzania_first_slugs(query_text: str) -> list[str]:
    lowered = (query_text or "").lower()
    slugs: list[str] = []
    for keyword, herb_slugs in TZ_FIRST_HERBS.items():
        if keyword in lowered:
            for slug in herb_slugs:
                if slug not in slugs:
                    slugs.append(slug)
    return slugs


# Well-known botanical (Latin) names for common herbs whose scraped
# botanical_name field came through empty. Universal binomials, not medical data.
SCIENTIFIC_NAMES: dict[str, str] = {
    "garlic": "Allium sativum", "ginger": "Zingiber officinale",
    "clove": "Syzygium aromaticum", "turmeric": "Curcuma longa",
    "neem": "Azadirachta indica", "aloe-vera": "Aloe vera",
    "lemon": "Citrus limon", "lemongrass": "Cymbopogon citratus",
    "hibiscus": "Hibiscus sabdariffa", "mint": "Mentha spicata",
    "fennel": "Foeniculum vulgare", "fenugreek": "Trigonella foenum-graecum",
    "basil": "Ocimum basilicum", "cinnamon": "Cinnamomum verum",
    "cardamom": "Elettaria cardamomum", "coriander": "Coriandrum sativum",
    "cumin": "Cuminum cyminum", "black-seed": "Nigella sativa",
    "sesame": "Sesamum indicum", "nutmeg": "Myristica fragrans",
    "pomegranate": "Punica granatum", "castor": "Ricinus communis",
    "coconut-virgin-coconut-oil": "Cocos nucifera", "mustard-seed": "Brassica nigra",
    "senna": "Senna alexandrina", "tulsi": "Ocimum tenuiflorum",
    "chilli-peppers": "Capsicum annuum", "papaya": "Carica papaya",
    "olive-leaf": "Olea europaea",
}


def scientific_name(slug: str) -> str:
    return SCIENTIFIC_NAMES.get(slug, "")


def is_tanzania_common(slug: str) -> bool:
    return slug in TANZANIA_COMMON or slug in HERB_SW or slug.startswith("local-")


def availability_swahili(slug: str) -> str:
    if slug in TANZANIA_COMMON:
        return TANZANIA_COMMON[slug]
    return GENERIC_TZ_AVAILABILITY


def condition_swahili(slug: str) -> str:
    base = slug.split(":")[-1]
    if base in CONDITION_SW:
        return CONDITION_SW[base]
    # perspective pages ("...an-ayurvedic-perspective") reuse the core mapping
    for key, value in CONDITION_SW.items():
        if base.startswith(key):
            return value
    return ""


def herb_swahili(slug: str) -> str:
    return HERB_SW.get(slug, "")
