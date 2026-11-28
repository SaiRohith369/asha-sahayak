"""Danger-sign rule layer. Runs BEFORE any AI model and cannot be overridden by it.

Design choices (all deliberate):
  * Over-sensitive on purpose: a false alarm costs one referral, a miss can cost a life.
  * No negation handling: "bleeding nahi hai" still alerts. We never guess that a danger sign is absent.
  * Every alert lists the exact words that triggered it, so the rules are auditable.
  * Rules are plain data below. A clinician can read and edit them without touching the engine.

SAMPLE RULES: they must be checked against the official protocol text before real use.
"""
import re
from dataclasses import dataclass, field

from .textnorm import Ctx, Group, normalize

# --------------------------------------------------------------------------------------
# Vocabulary: English, Hinglish, Devanagari Hindi, Telugu script, Telugu in Latin letters
# --------------------------------------------------------------------------------------
G = {}


def vocab(name, *terms):
    G[name] = Group(name, terms)
    return G[name]


vocab("PREG", "pregnant", "pregnancy", "pregnent", "pregnency", "preg", "garbhvati", "garbhwati", "garbhavati",
      "garbh", "garbhini", "gharbini", "expecting", "trimester", "months pregnant", "mahine ki", "mahina ki",
      "hafte ki", "anc", "गर्भवती", "गर्भ", "गर्भावस्था", "प्रेग्नेंट", "प्रेग्नेंसी", "గర్భిణి", "గర్భిణీ",
      "గర్భవతి", "గర్భం", "garbham", "garbhini stree")
vocab("DELIV", "delivery", "delivered", "prasav", "prasavam", "labour", "labor", "after delivery", "post delivery",
      "postpartum", "post partum", "postnatal", "after birth", "kanpu", "kanpu tarvata", "just delivered",
      "delivery ke baad", "प्रसव", "डिलीवरी", "डिलीवरी के बाद", "प्रसव के बाद", "కాన్పు", "కాన్పు తర్వాత",
      "ప్రసవం", "ప్రసవం తర్వాత", "delivery tarvata")
vocab("BABY", "baby", "newborn", "new born", "infant", "bachcha", "bachha", "baccha", "bacha", "bachche", "bachchi",
      "navjaat", "nawjat", "shishu", "chhota bachcha", "pilla", "pillodu", "pasivadu", "biddaku", "bidda",
      "day old", "days old", "नवजात", "बच्चा", "बच्चे", "बच्ची", "शिशु", "बेबी", "శిశువు", "బిడ్డ", "పాప",
      "బాబు", "పసిబిడ్డ", "పిల్లవాడు", "పిల్ల", "toddler", "child")
vocab("SEVERE_Q", "severe", "very severe", "bahut", "bohot", "tez", "tej", "zyada", "jyada", "unbearable",
      "too much", "terrible", "extreme", "heavy", "तेज", "तेज़", "ज्यादा", "बहुत", "तीव्र", "తీవ్ర", "చాలా", "ఎక్కువ",
      "chala", "ekkuva", "theevra")

vocab("BLEED_STRONG", "bleeding", "bleed", "bleding", "blood loss", "blood coming", "blood is coming",
      "blood flowing", "blood discharge", "khoon aa raha", "khoon aa rahi", "khoon beh", "khoon bah",
      "khoon nikal", "khun aa", "khun beh", "raktasrav", "rakthasravam", "raktasravam", "raktham vastondi",
      "raktham karuthondi", "raktham padutondi", "blood padtondi", "रक्तस्राव", "खून आ रहा", "खून आ रही",
      "खून बह", "खून निकल", "ब्लीडिंग", "रक्त बह", "రక్తస్రావం", "రక్తస్రావము", "రక్తం కారుతోంది",
      "రక్తం పడుతోంది", "రక్తం వస్తోంది", "బ్లీడింగ్", "రక్తం కారుతున్నది", "blood aa raha", "blood aa rahi")
vocab("BLEED_WEAK", "khoon", "khun", "raktham", "खून", "रक्त", "రక్తం")
vocab("FITS", "fits", "fitts", "fitz", "convulsion", "convulsions", "convulsing", "seizure", "seizures", "eclampsia",
      "daura", "daure", "daura pad", "mirgi", "jhatke", "jhatka", "murcha", "murchha", "akdan", "body akad",
      "फिट्स", "दौरा", "दौरे", "मिर्गी", "झटके", "झटका", "अकड़न", "ఫిట్స్", "మూర్ఛ", "మూర్చ", "మూర్ఛలు")
vocab("LOC", "unconscious", "unconcious", "faint", "fainted", "fainting", "passed out", "collapsed",
      "not responding", "behosh", "behoshi", "bhosh", "hosh nahi", "hosh me nahi", "not waking", "wake up nahi",
      "बेहोश", "बेहोशी", "होश नहीं", "spruha ledu", "spruha lekunda", "స్పృహ లేదు", "స్పృహ తప్పి",
      "స్పృహ తప్పింది", "స్పృహ కోల్పో", "మూర్ఛపోయింది", "padipoyindi", "kinda padipoyindi")
vocab("HEADACHE", "headache", "head ache", "sir dard", "sirdard", "sar dard", "sardard", "sir me dard", "sir mein dard",
      "सिरदर्द", "सिर दर्द", "सर दर्द", "सिर में दर्द", "thala noppi", "thalanoppi", "tala noppi", "talanoppi",
      "తలనొప్పి", "తల నొప్పి")
vocab("BLURRY", "blurred vision", "blurry vision", "blur vision", "vision blurred", "blurred", "cannot see",
      "can't see", "dhundhla", "dhundla", "dhundhli", "aankhon ke aage andhera", "nazar kamzor", "dikhai nahi",
      "dikhta nahi", "धुंधला", "धुंधलापन", "दिखाई नहीं", "आँखों के आगे अँधेरा", "చూపు మసక", "కళ్ళు మసక",
      "కళ్లు మసక", "మసకగా", "chupu masaka", "kallu masaka", "kanipinchatam ledu", "చూపు కనిపించడం లేదు")
vocab("SWELL", "swelling", "swollen", "sujan", "soojan", "sujhi", "सूजन", "सूजी", "వాపు", "vaapu", "vapu",
      "puffy face", "face swelling")
vocab("HIGHBP", "bp high", "high bp", "bp zyada", "bp jyada", "bp badh", "bp badha", "bp ekkuva", "bp ekuva", "बीपी हाई", "बीपी ज्यादा", "बीपी बढ़", "बीपी बढ़ा", "रक्तचाप ज्यादा",
      "రక్తపోటు ఎక్కువ", "బీపీ ఎక్కువ", "హై బీపీ", "bp high ga")
vocab("NOMOVE", "not moving", "no movement", "movement kam", "less movement", "reduced movement", "hilna band",
      "hil nahi", "hilta nahi", "hilna nahi", "kadalatam ledu", "kadalatledu", "kadalika ledu",
      "हिल नहीं", "हिलता नहीं", "हलचल नहीं", "हलचल कम", "हिलना बंद", "కదలడం లేదు", "కదలిక లేదు", "కదలట్లేదు",
      "కదలడంలేదు", "కదలికలు తగ్గ", "కదలిక తగ్గ")
vocab("FETAL_MOVE", "baby not moving in womb", "fetal movement", "foetal movement", "baby kick", "pet me baby hil",
      "pet mein baby hil", "पेट में बच्चा हिल", "पेट में हलचल", "కడుపులో బిడ్డ కదలడం", "కడుపులో కదలిక")
vocab("LEAK_SPECIFIC", "water broke", "waters broke", "water breaking", "leaking fluid", "fluid leaking",
      "paani toot", "pani toot", "paani tut", "pani tut", "पानी टूट", "पानी का रिसाव", "ఉమ్మనీరు", "నీళ్లు కారుతున్నాయి",
      "నీళ్ళు కారుతున్నాయి", "నీరు కారుతోంది", "neellu karutunnayi", "neellu karuthunnayi", "niru karutondi",
      "water poyindi", "నీళ్లు పోయాయి")
vocab("LEAK_GENERIC", "paani nikal", "pani nikal", "paani beh", "pani beh", "water leak", "leaking water",
      "पानी निकल", "पानी बह", "neellu padutunnayi", "నీళ్లు పడుతున్నాయి")
vocab("ABDPAIN", "abdominal pain", "stomach pain", "belly pain", "pain in abdomen", "pet dard", "pet me dard",
      "pet mein dard", "pet ka dard", "petdard", "पेट दर्द", "पेट में दर्द", "kadupu noppi", "kadupulo noppi",
      "kadupu nonpi", "కడుపు నొప్పి", "కడుపులో నొప్పి")
vocab("PAINW", "pain", "painful", "paining", "dard", "dukh", "pida", "noppi", "nonpi", "दर्द", "पीड़ा", "नोप्पी", "నొప్పి", "నొప్పులు")
vocab("ABDPART", "abdomen", "abdominal", "stomach", "belly", "pet", "kadupu", "kadupulo", "पेट", "కడుపు", "కడుపులో")
vocab("HEADPART", "head", "sir", "sar", "thala", "tala", "सिर", "सर", "తల")
vocab("CHESTPART", "chest", "seene", "seena", "chhati", "chaati", "chati", "gundelo", "gunde", "छाती", "सीने", "सीना", "ఛాతీ", "ఛాతి", "గుండె", "గుండెలో")
vocab("FEVER", "fever", "fevr", "feverish", "high temperature", "body hot", "badan garam", "sharir garam",
      "bukhar", "bukhaar", "bukar", "jwaram", "jvaram", "jwar", "jwara", "बुखार", "ज्वर", "జ్వరం", "జ్వరము")
vocab("BREATH", "breathless", "breathlessness", "short of breath", "shortness of breath", "difficulty breathing",
      "trouble breathing", "cannot breathe", "can't breathe", "unable to breathe", "saans phool", "saans phoolna",
      "saans lene me", "saans nahi", "sans phool", "sans lene", "सांस फूल", "सांस लेने में", "साँस फूल",
      "साँस लेने में", "सांस नहीं", "ayasam", "aayasam", "oopiri", "ఆయాసం", "ఊపిరి ఆడ", "ఊపిరి తీసుకోవడం",
      "ఊపిరాడ", "ఊపిరి")
vocab("FASTBREATH", "fast breathing", "breathing fast", "breathes fast", "rapid breathing", "fast breath",
      "tez saans", "tez saas", "saans tez", "jaldi jaldi saans", "jaldi saans", "saans jaldi", "tej sans",
      "तेज सांस", "तेज़ साँस", "सांस तेज", "तेज साँस", "जल्दी जल्दी सांस", "ఊపిరి వేగంగా", "వేగంగా ఊపిరి",
      "తొందరగా ఊపిరి", "oopiri vegamga", "vegamga oopiri")
vocab("CHESTIN", "chest indrawing", "chest going in", "chest retraction", "ribs sucking", "pasli chal",
      "pasliyan dhans", "पसली चल", "छाती धंस", "రొమ్ము లోపలికి", "ఛాతీ లోపలికి")
vocab("PALE_SEVERE", "very pale", "severe anaemia", "severe anemia", "bahut kamzori", "hands white", "palms white",
      "hatheli safed", "bahut safed", "पीली हथेली", "हथेली सफेद", "बहुत कमज़ोरी", "చేతులు తెల్లగా", "అరచేతులు తెల్లగా",
      "తీవ్రమైన రక్తహీనత")
vocab("FEED_STOP", "not feeding", "not sucking", "stopped feeding", "stopped sucking", "refusing feed",
      "not taking feed", "dudh nahi pi", "doodh nahi pi", "dudh nahi pee", "doodh nahi pita",
      "dudh pi nahi", "doodh pi nahi", "breast nahi le", "paalu thagadam ledu", "palu thagatledu",
      "paalu tagatledu", "paalu teesukovadam ledu", "palu tagatam ledu", "दूध नहीं पी", "दूध नहीं पीता",
      "दूध पी नहीं", "दूध नहीं ले", "स्तनपान नहीं कर", "పాలు తాగడం లేదు", "పాలు తాగట్లేదు", "పాలు తీసుకోవడం లేదు",
      "పాలు త్రాగడం లేదు")
vocab("YELLOW", "yellow", "yellowish", "jaundice", "peela", "peeli", "pila", "pili", "pilia", "peeliya", "पीला",
      "पीली", "पीलिया", "पीलापन", "పసుపు", "పచ్చ", "పచ్చకామెర్లు", "pasupu", "pachha", "pacha kamerlu", "kamerlu")
vocab("COLD_BABY", "cold to touch", "body cold", "baby cold", "thanda", "thandi", "hypothermia", "not warm",
      "ठंडा", "ठंडी", "ठण्डा", "చల్లగా", "చల్లబడ", "thandaga", "challaga")
vocab("LETHARGY", "lethargic", "lethargy", "sleepy", "very sleepy", "drowsy", "weak", "very weak", "limp",
      "floppy", "not crying", "weak cry", "not active", "inactive", "susti", "sust", "kamzor", "bahut kamzor",
      "nahi rota", "rota nahi", "ro nahi", "uthta nahi", "uth nahi", "सुस्त", "सुस्ती", "कमज़ोर", "कमजोर", "रो नहीं",
      "नहीं रो", "उठ नहीं", "నీరసం", "నీరసంగా", "ఏడవడం లేదు", "ఏడవట్లేదు", "nirasam", "yedavadam ledu")
vocab("BLUE", "blue", "bluish", "neela", "neeli", "nila", "blue lips", "नीला", "नीली", "నీలం", "నీలి")
vocab("CORD", "cord", "umbilical", "nabhi", "naal", "naabhi", "नाभि", "नाल", "బొడ్డు", "boddu", "boddhu")
vocab("INFECT", "pus", "puss", "peep", "pak", "discharge", "red", "redness", "laal", "laali", "swollen", "smell",
      "badbu", "smelly", "oozing", "चीము", "చీము", "ఎరుపు", "ఎర్రగా", "लाल", "मवाद", "पस", "बदबू")
vocab("FOUL", "foul smell", "foul smelling", "bad smell", "smelly", "smells bad", "badbu", "badboo", "badbudar",
      "बदबू", "बदबूदार", "दुर्गंध", "దుర్వాసన", "వాసన", "durvasana", "vasana")
vocab("DIARRHEA", "diarrhoea", "diarrhea", "diarhea", "loose motion", "loose motions", "loose stool",
      "watery stool", "dast", "daast", "dasth", "patla pakhana", "patli potty", "दस्त", "पतला पाखाना",
      "virechanalu", "virechanam", "విరేచనాలు", "విరేచనం")
vocab("BLOODSTOOL", "blood in stool", "bloody stool", "stool me khoon", "potty me khoon", "dast me khoon",
      "khoon wali potty", "मल में खून", "खून वाला दस्त", "రక్త విరేచనాలు", "raktha virechanalu",
      "raktham virechanalu")
vocab("SUNKEN", "sunken eyes", "eyes sunken", "eyes sunk", "aankhein dhans", "aankhen dhans", "ankhen andar",
      "आंखें धंस", "आँखें धंस", "కళ్ళు లోపలికి", "కళ్లు లోపలికి", "kallu lopaliki")
vocab("NODRINK", "not drinking", "unable to drink", "cannot drink", "refusing water", "paani nahi pi",
      "pani nahi pi", "water nahi pi", "पानी नहीं पी", "నీళ్లు తాగడం లేదు", "నీళ్ళు తాగడం లేదు",
      "neellu thagadam ledu", "neellu tagatledu")
vocab("CHEST_PAIN", "chest pain", "chest pressure", "seene me dard", "seene mein dard", "chhati me dard",
      "chaati me dard", "सीने में दर्द", "छाती में दर्द", "ఛాతీ నొప్పి", "ఛాతిలో నొప్పి", "chati noppi",
      "chaati noppi", "gundelo noppi", "గుండెలో నొప్పి")
vocab("STROKE", "face droop", "face drooping", "slurred speech", "speech slurred", "one side weakness",
      "weakness one side", "paralysis", "paralyzed", "lakwa", "lakva", "mooh tedha", "munh tedha", "लकवा",
      "मुंह टेढ़ा", "मुँह टेढ़ा", "pakshavatham", "పక్షవాతం", "మాట తడబడ", "నోరు వంకర", "noru vankara")

# Routine phrases that contain scary words ("blood pressure", "blood test"): removed before matching.
BENIGN = [normalize(p) for p in [
    "blood pressure", "blood test", "blood group", "blood donor", "blood bank", "blood sugar", "khoon ki kami",
    "khoon ki jaanch", "khoon ki janch", "खून की कमी", "खून की जांच", "రక్తపరీక్ష", "రక్త హీనత", "రక్తహీనత",
]]

ALIASES = [(normalize("high blood pressure"), normalize("bp high")), (normalize("raised blood pressure"), normalize("bp high")),
           (normalize("blood pressure high"), normalize("bp high")), (normalize("blood pressure zyada"), normalize("bp high"))]

# --------------------------------------------------------------------------------------
# Rule definitions
# --------------------------------------------------------------------------------------
@dataclass
class Trigger:
    groups: list          # ALL of these vocabulary groups must match (each group = OR of its terms)
    level: str = "RED"    # RED = refer now, AMBER = urgent check


@dataclass
class Rule:
    id: str
    title_en: str
    title_hi: str
    title_te: str
    action_en: str
    protocol_ref: str
    triggers: list = field(default_factory=list)


def T(*names, level="RED"):
    return Trigger([G[n] for n in names], level)


RULES = [
    Rule("BLEED-01", "Bleeding (pregnancy, delivery or after birth)", "खून बहना (ब्लीडिंग)", "రక్తస్రావం",
         "Lay her down, call 108 or arrange transport to the hospital now, keep her MCP card with her and go along. "
         "If she is not pregnant or recently delivered, still refer if bleeding is heavy or does not stop.",
         "ANC-03", [T("BLEED_STRONG"), T("BLEED_WEAK", "PREG"), T("BLEED_WEAK", "DELIV")]),
    Rule("FITS-01", "Fits or unconscious", "दौरे / बेहोशी", "ఫిట్స్ / స్పృహ కోల్పోవడం",
         "Protect from injury, turn on her side, put nothing in the mouth, and arrange emergency transport (108).",
         "GEN-01", [T("FITS"), T("LOC")]),
    Rule("PREECL-01", "Severe headache / blurred vision / swelling in pregnancy (possible pre-eclampsia)",
         "तेज़ सिरदर्द / धुंधला दिखना / सूजन (गर्भावस्था)", "తీవ్రమైన తలనొప్పి / చూపు మసకబారడం / వాపు (గర్భం)",
         "Measure BP if you can and take her to the hospital without delay.", "ANC-04",
         [T("HEADACHE", "BLURRY"), T("BLURRY", "PREG"), T("HEADACHE", "PREG", "SEVERE_Q"), T("HEADPART", "PAINW", "PREG", "SEVERE_Q"),
          T("HEADACHE", "PREG", level="AMBER"), T("HEADPART", "PAINW", "PREG", level="AMBER"), T("SWELL", "PREG", level="AMBER"), T("HIGHBP", "PREG")]),
    Rule("FMOVE-01", "Baby not moving or moving less in the womb", "पेट में बच्चे की हलचल कम / बंद",
         "కడుపులో బిడ్డ కదలికలు తగ్గడం", "Refer to the hospital today for a check.", "ANC-03",
         [T("NOMOVE", "PREG"), T("FETAL_MOVE", "NOMOVE"), T("FETAL_MOVE", level="AMBER")]),
    Rule("WATER-01", "Water broke / fluid leaking", "पानी टूटना / पानी का रिसाव", "ఉమ్మనీరు కారడం",
         "Refer to the hospital now, especially if before the due date.", "DEL-01",
         [T("LEAK_SPECIFIC"), T("LEAK_GENERIC", "PREG"), T("LEAK_GENERIC", "DELIV")]),
    Rule("ABDP-01", "Abdominal pain in pregnancy", "गर्भावस्था में पेट दर्द", "గర్భంలో కడుపు నొప్పి",
         "Severe or continuous pain needs the hospital now; otherwise get her checked urgently.", "ANC-03",
         [T("ABDPAIN", "PREG", "SEVERE_Q"), T("ABDPART", "PAINW", "PREG", "SEVERE_Q"), T("ABDPAIN", "PREG", level="AMBER"),
          T("ABDPART", "PAINW", "PREG", level="AMBER")]),
    Rule("FEVER-01", "Fever in pregnancy / after delivery / baby", "बुखार (गर्भवती, प्रसव के बाद, शिशु)",
         "జ్వరం (గర్భిణి, కాన్పు తర్వాత, శిశువు)", "Refer. Fever in a newborn or a new mother is always urgent.",
         "PNC-02", [T("FEVER", "BABY"), T("FEVER", "DELIV"), T("FEVER", "PREG", level="AMBER")]),
    Rule("BREATH-01", "Difficulty or fast breathing", "सांस फूलना / तेज़ सांस", "ఆయాసం / ఊపిరి ఇబ్బంది",
         "Keep her sitting up and refer now.", "CHD-02",
         [T("FASTBREATH"), T("CHESTIN"), T("BREATH", "PREG"), T("BREATH", "BABY"), T("BREATH", level="AMBER")]),
    Rule("ANAEM-01", "Severe anaemia signs in pregnancy", "गर्भावस्था में गंभीर खून की कमी",
         "గర్భంలో తీవ్రమైన రక్తహీనత", "Refer for Hb test and treatment at the hospital.", "ANC-05",
         [T("PALE_SEVERE", "PREG")]),
    Rule("PPFOUL-01", "Foul-smelling discharge after delivery", "प्रसव के बाद बदबूदार स्राव",
         "కాన్పు తర్వాత దుర్వాసన స్రావం", "Refer: possible infection.", "PNC-02", [T("FOUL", "DELIV")]),
    Rule("NBFEED-01", "Baby not feeding", "नवजात दूध नहीं पी रहा", "శిశువు పాలు తాగడం లేదు",
         "A baby who stops feeding is a danger sign. Keep the baby warm and refer now.", "NB-02", [T("FEED_STOP")]),
    Rule("NBJAUN-01", "Yellow baby (jaundice)", "नवजात में पीलापन", "శిశువులో పచ్చకామెర్లు",
         "Refer, especially if yellow in the first 24 hours or on palms and soles.", "NB-02", [T("YELLOW", "BABY")]),
    Rule("NBCOLD-01", "Baby cold to touch", "नवजात का शरीर ठंडा", "శిశువు శరీరం చల్లగా",
         "Skin-to-skin warmth on the way, refer now.", "NB-02", [T("COLD_BABY", "BABY")]),
    Rule("NBLETH-01", "Baby sleepy, weak, not crying or not moving", "नवजात सुस्त / रो नहीं रहा",
         "శిశువు నీరసం / ఏడవడం లేదు", "Refer now.", "NB-02",
         [T("LETHARGY", "BABY"), T("NOMOVE", "BABY")]),
    Rule("NBBLUE-01", "Baby blue", "नवजात नीला पड़ना", "శిశువు నీలం రంగు", "Refer now.", "NB-02",
         [T("BLUE", "BABY")]),
    Rule("NBCORD-01", "Cord red, swollen or discharging pus", "नाभि में लालिमा / मवाद", "బొడ్డులో ఎరుపు / చీము",
         "Refer if redness spreads or the baby is unwell; do not apply anything on the cord.", "NB-05",
         [T("CORD", "INFECT", level="AMBER")]),
    Rule("DIAR-01", "Diarrhoea with a danger sign", "दस्त के साथ खतरे के संकेत", "విరేచనాలతో ప్రమాద సూచనలు",
         "Start ORS on the way and refer now.", "CHD-01",
         [T("BLOODSTOOL"), T("DIARRHEA", "SUNKEN"), T("DIARRHEA", "NODRINK"), T("DIARRHEA", "LETHARGY"),
          T("DIARRHEA", "BABY", "FEVER", level="AMBER")]),
    Rule("CHEST-01", "Chest pain", "सीने में दर्द", "ఛాతీ నొప్పి", "Keep her resting and call 108.", "NCD-01",
         [T("CHEST_PAIN"), T("CHESTPART", "PAINW")]),
    Rule("STROKE-01", "Stroke signs", "लकवे के लक्षण", "పక్షవాతం లక్షణాలు", "Call 108 now.", "NCD-01", [T("STROKE")]),
    Rule("HBP-01", "High blood pressure", "बीपी ज्यादा", "రక్తపోటు ఎక్కువ",
         "Re-check BP after rest. If 180/120 or higher, or she has symptoms, refer now.", "NCD-01",
         [T("HIGHBP", level="AMBER")]),
]

# --------------------------------------------------------------------------------------
# Numeric rules (read from the raw text before normalisation strips the punctuation)
# --------------------------------------------------------------------------------------
_BP = re.compile(r"(?<!\d)(\d{2,3})\s*[/\\]\s*(\d{2,3})(?!\d)")
_HB = re.compile(r"\b(?:hb|hemoglobin|haemoglobin)\s*[:=]?\s*(\d{1,2}(?:\.\d)?)", re.I)


def _numeric_alerts(raw: str, ctx: Ctx):
    preg = bool(ctx.group(G["PREG"]))
    out = []
    for m in _BP.finditer(raw):
        sys_, dia = int(m.group(1)), int(m.group(2))
        if not (60 <= sys_ <= 300 and 30 <= dia <= 200 and sys_ > dia):
            continue
        if preg and (sys_ >= 140 or dia >= 90):
            out.append(("RED", "BP-NUM-01", f"BP {sys_}/{dia} in pregnancy (140/90 or above)", "ANC-04", m.group(0)))
        elif sys_ >= 180 or dia >= 120:
            out.append(("RED", "BP-NUM-02", f"BP {sys_}/{dia} (180/120 or above)", "NCD-01", m.group(0)))
        elif sys_ >= 140 or dia >= 90:
            out.append(("AMBER", "BP-NUM-03", f"BP {sys_}/{dia} is high, re-check after rest", "NCD-01", m.group(0)))
    if preg:
        for m in _HB.finditer(raw):
            hb = float(m.group(1))
            if hb < 7:
                out.append(("RED", "HB-NUM-01", f"Hb {hb} g/dl in pregnancy (below 7: severe anaemia)", "ANC-05", m.group(0)))
            elif hb < 11:
                out.append(("AMBER", "HB-NUM-02", f"Hb {hb} g/dl in pregnancy (below 11: anaemia)", "ANC-05", m.group(0)))
    return out


# --------------------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------------------
_RANK = {"AMBER": 1, "RED": 2}


def check(text: str):
    """Return a list of alerts (dicts), most severe first. Empty list = no danger sign found."""
    ctx = Ctx(text, BENIGN, ALIASES)
    alerts = []
    for rule in RULES:
        best = None
        for trig in rule.triggers:
            matched = []
            ok = True
            for grp in trig.groups:
                hit = ctx.group(grp)
                if not hit:
                    ok = False
                    break
                matched.append(hit[0])
            if ok and (best is None or _RANK[trig.level] > _RANK[best[0]]):
                best = (trig.level, matched)
        if best:
            alerts.append({
                "rule_id": rule.id, "level": best[0], "title_en": rule.title_en, "title_hi": rule.title_hi,
                "title_te": rule.title_te, "action_en": rule.action_en, "protocol_ref": rule.protocol_ref,
                "matched": best[1],
            })
    for level, rid, title, ref, matched in _numeric_alerts(text, ctx):
        alerts.append({"rule_id": rid, "level": level, "title_en": title, "title_hi": title, "title_te": title,
                       "action_en": "Refer as per protocol." if level == "RED" else "Re-check and get a doctor's opinion.",
                       "protocol_ref": ref, "matched": [matched]})
    alerts.sort(key=lambda a: -_RANK[a["level"]])
    return alerts


def top_level(alerts):
    return alerts[0]["level"] if alerts else None
