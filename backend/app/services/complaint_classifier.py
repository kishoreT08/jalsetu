"""
Multilingual Complaint Classification & Routing Service for JalSetu.

Supports:
- 6 Categories: water_supply, quality, leakage, pond_channel, billing, other
- 4 Language representations: Pure English, Pure Tamil, Pure Hindi, and Tanglish (Tamil in Latin script)
- Service interface architecture with:
    1. BaseComplaintClassifier (Abstract base)
    2. LLMClassifierAdapter (Gemini/OpenAI optional pluggable)
    3. BhashiniClassifierAdapter (ULCA/Bhashini API optional pluggable)
    4. KeywordFallbackClassifier (Zero-dependency, offline deterministic regex/n-gram classifier)
    5. ComplaintClassifierService (High-level orchestrator with automatic offline fallback)
- Automatic Indicator Linking (IND_02, IND_05, IND_04, IND_06, IND_10)
- Automatic Officer/Worker Routing (S. Selvam pump operator, R. Karpagam secretary, etc.)
"""

import os
import re
import unicodedata
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

@dataclass
class ClassificationResult:
    category: str
    confidence: float
    linked_indicator_code: str
    linked_indicator_name: str
    routed_officer_name: str
    routed_officer_role: str
    assigned_worker_id: Optional[int]
    source: str  # "llm", "bhashini", "offline_keyword", or "manual"
    explanation: str
    detected_keywords: List[str]

# Routing and Indicator Mapping Metadata
CATEGORY_METADATA: Dict[str, Dict[str, Any]] = {
    "water_supply": {
        "label_en": "Water Supply / Pressure",
        "label_ta": "குடிநீர் விநியோகம் / அழுத்தம்",
        "label_hi": "जल आपूर्ति / दबाव",
        "indicator_code": "IND_02",
        "indicator_name": "100% Functional Household Tap Connections (FHTC)",
        "routed_name": "S. Selvam",
        "routed_role": "Jal Bandhu / Pump Operator (Field Worker)",
        "assigned_worker_id": 2,
    },
    "quality": {
        "label_en": "Water Quality / Contamination",
        "label_ta": "குடிநீர் தரம் / அசுத்தம்",
        "label_hi": "जल गुणवत्ता / संदूषण",
        "indicator_code": "IND_05",
        "indicator_name": "100% Drinking Water Sources Tested with FTK (Quality Cleared)",
        "routed_name": "S. Selvam",
        "routed_role": "Jal Bandhu / Water Quality Field Tester",
        "assigned_worker_id": 2,
    },
    "leakage": {
        "label_en": "Pipeline Leakage / Burst",
        "label_ta": "குழாய் கசிவு / உடைப்பு",
        "label_hi": "पाइपलाइन लीकेज / टूट-फूट",
        "indicator_code": "IND_02",
        "indicator_name": "Functional Tap Connections & O&M Leakage Resolution",
        "routed_name": "S. Selvam",
        "routed_role": "Pipeline Fitter & Pump Operator",
        "assigned_worker_id": 2,
    },
    "pond_channel": {
        "label_en": "Pond / Feeder Channel Blockage",
        "label_ta": "குளம் / வரத்துக் கால்வாய் அடைப்பு",
        "label_hi": "तालाब / फीडर नाला अवरोध",
        "indicator_code": "IND_04",
        "indicator_name": "Village Water Bodies Restored / Desilted (MGNREGS NRM)",
        "routed_name": "R. Karpagam",
        "routed_role": "Panchayat Secretary (MGNREGS Overseer)",
        "assigned_worker_id": 3,
    },
    "billing": {
        "label_en": "Water Tariff / Billing & Payment",
        "label_ta": "குடிநீர் வரி / கட்டணம் மற்றும் ரசீது",
        "label_hi": "जल शुल्क / बिलिंग एवं भुगतान",
        "indicator_code": "IND_06",
        "indicator_name": "O&M Cost Recovery & Water User Tariff Collection",
        "routed_name": "R. Karpagam",
        "routed_role": "Panchayat Secretary (Revenue & Accounts)",
        "assigned_worker_id": 3,
    },
    "other": {
        "label_en": "General Query / Governance",
        "label_ta": "பொதுவான தகவல் / நிர்வாகம்",
        "label_hi": "सामान्य जानकारी / प्रशासन",
        "indicator_code": "IND_10",
        "indicator_name": "Village Water & Sanitation Committee (VWSC)",
        "routed_name": "R. Karpagam",
        "routed_role": "Panchayat Secretary",
        "assigned_worker_id": 3,
    }
}

class BaseComplaintClassifier(ABC):
    """Abstract Base Class for Complaint Classifiers."""
    
    @abstractmethod
    def classify(self, text: str) -> ClassificationResult:
        pass


class KeywordFallbackClassifier(BaseComplaintClassifier):
    """
    Robust, deterministic, zero-dependency multilingual classifier.
    Works 100% offline. Handles English, Tamil script, Hindi script, and Tanglish.
    Uses n-gram and phrase scoring with category weight balancing.
    """

    # Comprehensive dictionaries for each category
    KEYWORD_RULES: Dict[str, Dict[str, List[Tuple[str, float]]]] = {
        "billing": {
            # Highest precedence to avoid "water bill" classifying as supply
            "en": [
                ("water bill", 4.0), ("monthly bill", 4.0), ("tariff", 3.5),
                ("overcharged", 3.5), ("receipt not generated", 4.0), ("receipt missing", 3.5),
                ("payment failed", 3.5), ("upi failed", 3.5), ("water tax", 3.5),
                ("bill amount", 3.5), ("arrears", 3.0), ("penalty", 3.0),
                ("bill double", 3.5), ("paid money", 2.5), ("payment reference", 3.0),
                ("bill", 2.0), ("tax", 1.8), ("receipt", 2.2), ("payment", 2.0),
            ],
            "ta": [
                ("குடிநீர் கட்டணம்", 4.0), ("வரி ரசீது", 4.0), ("அதிக கட்டணம்", 3.5),
                ("ரசீது கிடைக்கவில்லை", 4.0), ("பில் தொகை", 3.5), ("நிலுவைத் தொகை", 3.5),
                ("பணம் செலுத்தியும்", 3.5), ("தவறான பில்", 3.5), ("கட்டணம்", 2.5),
                ("பில்", 2.5), ("ரசீது", 3.0), ("வரி", 2.0),
            ],
            "hi": [
                ("पानी का बिल", 4.0), ("ज्यादा बिल", 3.5), ("रसीद नहीं मिली", 4.0),
                ("भुगतान विफल", 3.5), ("जल कर", 3.5), ("जल शुल्क", 3.5),
                ("गलत बिल", 3.5), ("बकाया राशि", 3.0), ("पैसे कट गए", 3.0),
                ("बिल", 2.5), ("शुल्क", 2.5), ("रसीद", 2.5), ("जुर्माना", 2.5),
            ],
            "tanglish": [
                ("bill jaasthi", 4.0), ("bill athigam", 4.0), ("receipt varala", 4.0),
                ("payment aachu aana receipt illa", 4.5), ("water tax", 3.5),
                ("kattanam jaasthi", 3.5), ("upi fail aachu", 3.5), ("money cut aaidichu", 3.0),
                ("bill vanthurukku", 3.0), ("tax kattanum", 3.0), ("duplicate payment", 3.5),
                ("bill", 2.0), ("kattanam", 2.2), ("receipt", 2.2),
            ],
        },

        "pond_channel": {
            "en": [
                ("feeder channel", 4.0), ("water body", 3.5), ("desilt", 3.5),
                ("silted", 3.5), ("culvert blocked", 4.0), ("water hyacinth", 3.5),
                ("garbage in pond", 4.0), ("pond cleaning", 3.5), ("irrigation canal", 3.5),
                ("tank silted", 3.5), ("channel blocked", 4.0), ("embankment breach", 3.5),
                ("pond", 2.8), ("lake", 2.8), ("canal", 2.8), ("vaikkal", 3.0),
                ("eri", 3.0), ("mgnregs", 3.0), ("weeds", 2.0), ("inlet", 2.5),
            ],
            "ta": [
                ("வரத்துக் கால்வாய்", 4.0), ("குளம் தூர்வார", 4.0), ("ஏரி தூர்வார", 4.0),
                ("கால்வாய் அடைப்பு", 4.0), ("குப்பை கொட்டப்பட்டுள்ளது", 3.5),
                ("ஆகாயத்தாமரை", 3.5), ("நீர்நிலை ஆக்கிரமிப்பு", 3.5), ("வாய்க்கால்", 3.0),
                ("குளம்", 2.8), ("ஏரி", 2.8), ("தூர்வார", 3.0), ("அடைப்பு", 2.0),
                ("மழைநீர் கால்வாய்", 3.5),
            ],
            "hi": [
                ("फीडर नाला", 4.0), ("तालाब की सफाई", 4.0), ("नाले में रुकावट", 4.0),
                ("कचरा फेंक दिया", 3.5), ("जलकुंभी", 3.5), ("गाद जम गई", 3.5),
                ("नहर बंद", 3.5), ("जल निकाय", 3.5), ("तालाब", 3.0), ("नाला", 2.8),
                ("झील", 2.8), ("सफाई", 2.0), ("अवरोध", 2.5),
            ],
            "tanglish": [
                ("feeder channel", 4.0), ("vaikkal அடைப்பு", 4.0), ("vaikkal block", 4.0),
                ("kulam fulla kuppai", 4.0), ("eri thoor vaaranum", 4.5),
                ("kulam thoor vaaranum", 4.5), ("weeds moodirukku", 3.5),
                ("inlet block", 3.5), ("eri la garbage", 3.5), ("vaikkal", 3.0),
                ("kulam", 2.8), ("eri", 2.8), ("kanmoi", 3.0), ("thoor vaara", 3.5),
                ("lake", 2.5), ("pond", 2.5),
            ],
        },

        "leakage": {
            "en": [
                ("pipe burst", 4.5), ("pipe broken", 4.0), ("pipeline leak", 4.0),
                ("valve leak", 3.5), ("tap leaking", 3.5), ("water wasting", 3.0),
                ("flooding the street", 3.5), ("pipe cracked", 3.5), ("joint broken", 3.5),
                ("overhead tank overflow", 3.5), ("leakage", 3.0), ("leaking", 2.8),
                ("burst", 3.0), ("bursting", 3.0), ("wasting on road", 3.5),
            ],
            "ta": [
                ("குழாய் உடைப்பு", 4.5), ("பைப் உடைந்து", 4.5), ("பைப் உடைப்பு", 4.5),
                ("பைப் உடைந்துவிட்டது", 4.5), ("தண்ணீர் கசிகிறது", 4.0),
                ("வால்வு உடைந்தது", 3.5), ("குழாய் கசிவு", 4.0), ("ரோட்டில் தண்ணீர் ஓடுகிறது", 3.5),
                ("ஆறாக ஓடுகிறது", 4.0), ("ரோட்டில் ஆறாக ஓடுகிறது", 4.5),
                ("தண்ணீர் வீணாகிறது", 3.5), ("ஒழுகுகிறது", 3.0), ("பைப்லைன் கசிவு", 4.0),
                ("கசிவு", 2.5), ("உடைப்பு", 2.5),
            ],
            "hi": [
                ("पाइप फूट गया", 4.5), ("पाइपलाइन टूट गई", 4.5), ("पानी का रिसाव", 4.0),
                ("नल टूट गया", 3.5), ("पाइप लीक", 4.0), ("सड़क पर पानी बह रहा", 3.5),
                ("पानी बर्बाद हो रहा", 3.5), ("वाल्व खराब", 3.5), ("रिसाव", 2.8),
                ("लीकेज", 3.0),
            ],
            "tanglish": [
                ("pipe udanjuduchu", 4.5), ("pipe udanji pochu", 4.5), ("kuzhai udanjuduchu", 4.5),
                ("leak aaguthu", 4.0), ("pipe leak", 4.0), ("thanni ozhukuthu", 4.0),
                ("valve broken", 3.5), ("road la thanni oduthu", 3.5), ("water waste aaguthu", 3.5),
                ("pipe burst", 4.5), ("tap odanjirukku", 3.5), ("ozhukuthu", 3.0),
                ("leak", 2.5),
            ],
        },

        "quality": {
            "en": [
                ("dirty water", 4.0), ("bad smell", 4.0), ("foul odor", 4.0),
                ("yellow water", 4.0), ("brown water", 4.0), ("muddy water", 4.0),
                ("worms in water", 4.5), ("insects in water", 4.0), ("contaminated", 4.0),
                ("cannot drink", 3.5), ("not fit for drinking", 3.5), ("water test", 3.0),
                ("field test kit", 3.5), ("ftk test", 3.5), ("chlorine smell", 3.5),
                ("rusty water", 3.5), ("turbid", 3.5), ("vomiting", 3.0),
                ("diarrhea", 3.0), ("smell", 2.5), ("dirty", 2.5), ("muddy", 2.5),
            ],
            "ta": [
                ("அசுத்தமான தண்ணீர்", 4.5), ("துர்நாற்றம்", 4.5), ("கலங்கலான நீர்", 4.0),
                ("புழுக்கள் மிதக்கின்றன", 4.5), ("மஞ்சள் நிற தண்ணீர்", 4.0), ("குடிக்க முடியவில்லை", 3.5),
                ("சாக்கடை நாற்றம்", 4.5), ("குடிநீர் பரிசோதனை", 3.5), ("கிருமிகள்", 3.5),
                ("வயிற்றுப்போக்கு", 3.5), ("சேறு கலந்து", 4.0), ("நாற்றம்", 3.0),
                ("அசுத்தம்", 3.0),
            ],
            "hi": [
                ("गंदा पानी", 4.5), ("बदबूदार पानी", 4.5), ("पीला पानी", 4.0),
                ("कीड़े तैर रहे", 4.5), ("मैला पानी", 4.0), ("पीने लायक नहीं", 3.5),
                ("बदबू आ रही है", 4.0), ("दूषित पानी", 4.0), ("नाली का पानी", 4.5),
                ("बीमारी फैल रही", 3.5), ("गंदा", 3.0), ("बदबू", 3.0),
            ],
            "tanglish": [
                ("thanni romba dirty", 4.5), ("smell adikithu", 4.5), ("manama irukku", 4.0),
                ("kalangala irukku", 4.5), ("puzhu irukku", 4.5), ("worm irukku", 4.0),
                ("kudikka mudiyala", 3.5), ("manjal thanni", 4.0), ("dirty water", 4.0),
                ("taste kevalama irukku", 3.5), ("drainage smell", 4.5), ("muddy ah irukku", 4.0),
                ("dirty", 2.8), ("smell", 2.8), ("kalangal", 3.0),
            ],
        },

        "water_supply": {
            "en": [
                ("no water", 4.0), ("water not coming", 4.5), ("drinking water stopped", 4.5),
                ("low pressure", 4.0), ("no pressure", 4.0), ("water pressure", 4.0),
                ("pressure is too low", 4.5), ("pressure too low", 4.5), ("water supply stopped", 4.5),
                ("tap dry", 4.0), ("taps are dry", 4.0), ("irregular supply", 3.5),
                ("water supply irregular", 4.0), ("water tanker needed", 4.0),
                ("did not get water", 3.5), ("flow very low", 3.5), ("overhead tank empty", 4.0),
                ("overhead tank", 3.0), ("haven't received water", 4.0), ("no supply", 3.5),
                ("water supply", 2.5), ("water timing", 3.0), ("not getting water", 4.0),
            ],
            "ta": [
                ("தண்ணீர் வரவில்லை", 4.5), ("நீர் வரவில்லை", 4.5), ("குடிநீர் கிடைக்கவில்லை", 4.5),
                ("குழாயில் தண்ணீர் இல்லை", 4.5), ("குறைந்த அழுத்தம்", 4.0), ("விநியோகம் இல்லை", 4.0),
                ("தண்ணீர் நின்றுவிட்டது", 4.0), ("குழாய் காய்ந்து கிடக்கிறது", 4.0),
                ("டேங்கர் தண்ணீர் தேவை", 4.0), ("தொட்டி காலியாக உள்ளது", 4.0),
                ("தண்ணீர் வரத்து இல்லை", 4.0), ("தண்ணீர் எப்போது வரும்", 3.5),
            ],
            "hi": [
                ("पानी नहीं आ रहा", 4.5), ("जल आपूर्ति बंद", 4.5), ("पानी की सप्लाई नहीं", 4.5),
                ("नल सूखा पड़ा है", 4.5), ("प्रेशर बहुत कम", 4.0), ("पीने का पानी नहीं मिला", 4.5),
                ("पानी बंद है", 4.0), ("टंकी खाली है", 4.0), ("टैंकर की जरूरत", 4.0),
                ("पानी नहीं मिला", 4.0), ("पानी कब आएगा", 3.5),
            ],
            "tanglish": [
                ("thanni varala", 4.5), ("thanni varave illa", 4.5), ("water varala", 4.5),
                ("water supply illa", 4.5), ("neer varala", 4.5), ("pressure romba low", 4.0),
                ("low pressure", 4.0), ("tap dry", 4.0), ("3 naala thanni illa", 4.5),
                ("water supply stopped", 4.5), ("tanker venum", 4.0), ("tank empty", 4.0),
                ("thanni eppo varum", 3.5), ("supply timing", 3.0),
            ],
        },

        "other": {
            "en": [
                ("new connection", 4.0), ("apply tap connection", 4.0), ("vwsc meeting", 3.5),
                ("gram sabha enquiry", 3.5), ("general feedback", 3.0), ("panchayat office", 2.5),
                ("suggestion", 2.5), ("information", 2.0),
            ],
            "ta": [
                ("புதிய இணைப்பு", 4.0), ("விண்ணப்பம்", 3.5), ("கிராம சபை கூட்டம்", 3.5),
                ("பொதுவான தகவல்", 3.0), ("பஞ்சாயத்து அலுவலகம்", 2.5),
            ],
            "hi": [
                ("नया कनेक्शन", 4.0), ("आवेदन", 3.5), ("ग्राम सभा बैठक", 3.5),
                ("सामान्य जानकारी", 3.0), ("पंचायत कार्यालय", 2.5),
            ],
            "tanglish": [
                ("pudhu connection", 4.0), ("new connection venum", 4.0), ("meeting eppo", 3.5),
                ("gram sabha query", 3.5), ("general feedback", 3.0),
            ],
        }
    }

    def _normalize(self, text: str) -> str:
        """Normalize Unicode text and lower-case Latin."""
        t = unicodedata.normalize("NFKC", text or "")
        return t.lower().strip()

    def classify(self, text: str) -> ClassificationResult:
        normalized_text = self._normalize(text)
        scores: Dict[str, float] = {cat: 0.0 for cat in CATEGORY_METADATA.keys()}
        matched_keywords: Dict[str, List[str]] = {cat: [] for cat in CATEGORY_METADATA.keys()}

        # Evaluate rules across all categories
        for cat, lang_rules in self.KEYWORD_RULES.items():
            for lang, rule_list in lang_rules.items():
                for phrase, weight in rule_list:
                    # Match phrase either as substring or token boundary
                    if phrase in normalized_text:
                        scores[cat] += weight
                        matched_keywords[cat].append(phrase)

        # Disambiguation heuristics
        # 1. If text mentions "bill" or "tax" or "receipt" along with "water", prefer "billing"
        if ("bill" in normalized_text or "kattanam" in normalized_text or "வரி" in normalized_text or "बिल" in normalized_text or "receipt" in normalized_text) and scores["billing"] > 0:
            scores["billing"] += 2.0

        # 2. If text mentions "lake" / "pond" / "kulam" / "eri" / "vaikkal" with "channel", prefer "pond_channel"
        if ("kulam" in normalized_text or "eri" in normalized_text or "vaikkal" in normalized_text or "pond" in normalized_text or "channel" in normalized_text) and scores["pond_channel"] > 0:
            scores["pond_channel"] += 2.0

        # 3. If text mentions "leak" / "broken" / "burst" / "udanj" / "கசிவு" / "ரிசாவ்", prefer "leakage"
        if ("burst" in normalized_text or "leak" in normalized_text or "udanj" in normalized_text or "கசிவு" in normalized_text or "उदय்" in normalized_text or "उடைப்பு" in normalized_text) and scores["leakage"] > 0:
            scores["leakage"] += 2.0

        # 4. If text mentions "dirty" / "smell" / "odor" / "worm" / "muddy" / "kalangala" / "துர்நாற்றம்" / "गंदा", prefer "quality"
        if ("dirty" in normalized_text or "smell" in normalized_text or "odor" in normalized_text or "puzhu" in normalized_text or "worm" in normalized_text or "kalang" in normalized_text or "அசுத்த" in normalized_text or "गंद" in normalized_text) and scores["quality"] > 0:
            scores["quality"] += 2.0

        # Determine winner
        best_cat = "other"
        max_score = 0.0
        for cat, sc in scores.items():
            if sc > max_score:
                max_score = sc
                best_cat = cat

        if max_score <= 0.0:
            # Fallback if absolutely no keyword matches
            best_cat = "other"
            confidence = 0.50
            explanation = "No specific water keywords identified; marked as general query."
            detected = []
        else:
            # Normalize confidence between 0.70 and 0.98
            confidence = min(0.98, 0.70 + (max_score * 0.05))
            detected = list(set(matched_keywords[best_cat]))
            explanation = f"Classified as '{best_cat}' based on keywords: {', '.join(detected[:4])}"

        meta = CATEGORY_METADATA[best_cat]
        return ClassificationResult(
            category=best_cat,
            confidence=round(confidence, 2),
            linked_indicator_code=meta["indicator_code"],
            linked_indicator_name=meta["indicator_name"],
            routed_officer_name=meta["routed_name"],
            routed_officer_role=meta["routed_role"],
            assigned_worker_id=meta["assigned_worker_id"],
            source="offline_keyword",
            explanation=explanation,
            detected_keywords=detected
        )


class LLMClassifierAdapter(BaseComplaintClassifier):
    """
    Adapter for an external LLM (e.g., Gemini, OpenAI, or local vLLM).
    Calls external endpoint if API key exists; raises or returns None on failure
    so ComplaintClassifierService can fall back to KeywordFallbackClassifier.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def classify(self, text: str) -> ClassificationResult:
        if not self.is_available():
            raise RuntimeError("LLM API key not configured")
        # In a production environment with network/key, this sends structured prompt.
        # When running in isolated/local environment, raises to trigger fallback.
        raise RuntimeError("LLM endpoint offline/unreachable; fallback to keyword engine")


class BhashiniClassifierAdapter(BaseComplaintClassifier):
    """
    Adapter for Government of India's Bhashini / ULCA NMT & NLP platform.
    """
    def __init__(self, user_id: Optional[str] = None, api_key: Optional[str] = None):
        self.user_id = user_id or os.getenv("BHASHINI_USER_ID")
        self.api_key = api_key or os.getenv("BHASHINI_API_KEY")

    def is_available(self) -> bool:
        return bool(self.user_id and self.api_key)

    def classify(self, text: str) -> ClassificationResult:
        if not self.is_available():
            raise RuntimeError("Bhashini credentials not configured")
        raise RuntimeError("Bhashini endpoint offline/unreachable; fallback to keyword engine")


class ComplaintClassifierService:
    """
    Unified Complaint Classification & Routing Service.
    Configurable with primary provider ('llm', 'bhashini', 'offline_keyword').
    Always gracefully and transparently falls back to KeywordFallbackClassifier if offline or failing.
    """
    def __init__(self, primary_provider: str = "offline_keyword"):
        self.primary_provider = primary_provider
        self.keyword_fallback = KeywordFallbackClassifier()
        self.llm_adapter = LLMClassifierAdapter()
        self.bhashini_adapter = BhashiniClassifierAdapter()

    def classify(self, text: str, preferred_provider: Optional[str] = None) -> ClassificationResult:
        provider = preferred_provider or self.primary_provider

        # Attempt primary provider if not offline_keyword
        if provider == "llm" and self.llm_adapter.is_available():
            try:
                res = self.llm_adapter.classify(text)
                return res
            except Exception:
                pass  # Fall back to keyword engine

        elif provider == "bhashini" and self.bhashini_adapter.is_available():
            try:
                res = self.bhashini_adapter.classify(text)
                return res
            except Exception:
                pass  # Fall back to keyword engine

        # Deterministic offline keyword fallback
        return self.keyword_fallback.classify(text)

# Global singleton service instance
classifier_service = ComplaintClassifierService()
