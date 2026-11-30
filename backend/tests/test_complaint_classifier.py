"""
Test Suite: 30 Multilingual Complaints Benchmark & Offline Classifier Validation.

Covers:
- 8 English complaints
- 8 Tamil script complaints
- 7 Hindi script complaints
- 7 Tanglish (Tamil in Latin script) complaints
Total: 30 complaints across all 6 categories:
(water_supply, quality, leakage, pond_channel, billing, other)

Acceptance Criteria:
- >= 85% correct category classification using offline keyword fallback
- Verified indicator linking (IND_02, IND_05, IND_04, IND_06, IND_10)
- Verified officer routing (S. Selvam pump operator / R. Karpagam secretary)
- Offline resilience when LLM/Bhashini adapters are unavailable
"""

import pytest
from app.services.complaint_classifier import (
    ComplaintClassifierService,
    KeywordFallbackClassifier,
    ClassificationResult
)

# Benchmark dataset: exactly 30 test cases
BENCHMARK_30_COMPLAINTS = [
    # --- English (8 cases) ---
    {
        "id": "EN-01",
        "lang": "en",
        "text": "We haven't received water supply for 3 days in Ward 2, taps are completely dry.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "EN-02",
        "lang": "en",
        "text": "Water pressure is too low to fill our ground-level pots this morning, please check the overhead tank.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "EN-03",
        "lang": "en",
        "text": "Tap water looks dirty brown and has a foul chemical smell, unsafe to drink.",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "EN-04",
        "lang": "en",
        "text": "Worms found inside drinking water tap in school street, please send water test kit urgently.",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "EN-05",
        "lang": "en",
        "text": "Major pipe burst on Karasangal Main Road, thousands of litres wasting on street.",
        "expected_category": "leakage",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "EN-06",
        "lang": "en",
        "text": "The feeder channel to Periya Eri is choked with plastic and weeds, inlet completely blocked.",
        "expected_category": "pond_channel",
        "expected_indicator": "IND_04",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "EN-07",
        "lang": "en",
        "text": "Received monthly water bill of Rs. 450 which is double the regular tariff, please rectify the bill amount.",
        "expected_category": "billing",
        "expected_indicator": "IND_06",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "EN-08",
        "lang": "en",
        "text": "How do I apply for a new household tap connection under Jal Jeevan Mission?",
        "expected_category": "other",
        "expected_indicator": "IND_10",
        "expected_officer": "R. Karpagam"
    },

    # --- Tamil Script (8 cases) ---
    {
        "id": "TA-01",
        "lang": "ta",
        "text": "எங்கள் வார்டில் கடந்த 3 நாட்களாக குடிநீர் விநியோகம் இல்லை, குழாய்கள் காய்ந்து கிடக்கின்றன.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TA-02",
        "lang": "ta",
        "text": "குடிநீர் தொட்டி காலியாக உள்ளது, மோட்டார் போட்டும் தண்ணீர் வரவில்லை.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TA-03",
        "lang": "ta",
        "text": "குழாயில் வரும் தண்ணீர் கலங்கலாகவும் துர்நாற்றத்துடனும் உள்ளது, குடிக்க முடியவில்லை.",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TA-04",
        "lang": "ta",
        "text": "குடிநீரில் புழுக்கள் மிதக்கின்றன, உடனடியாக குடிநீர் பரிசோதனை செய்ய வேண்டும்.",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TA-05",
        "lang": "ta",
        "text": "கோவில் தெருவில் மெயின் பைப் உடைந்து தண்ணீர் ரோட்டில் ஆறாக ஓடுகிறது.",
        "expected_category": "leakage",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TA-06",
        "lang": "ta",
        "text": "பெரிய ஏரி வரத்துக் கால்வாயில் குப்பை கொட்டப்பட்டு அடைப்பு ஏற்பட்டுள்ளது, தூர்வார வேண்டும்.",
        "expected_category": "pond_channel",
        "expected_indicator": "IND_04",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "TA-07",
        "lang": "ta",
        "text": "ஆன்லைனில் குடிநீர் வரி செலுத்தியும் ரசீது கிடைக்கவில்லை, நிலுவைத் தொகை காட்டுகிறது.",
        "expected_category": "billing",
        "expected_indicator": "IND_06",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "TA-08",
        "lang": "ta",
        "text": "புதிய குடிநீர் இணைப்பு பெறுவதற்கான கிராம சபை விண்ணப்பப் படிவம் எங்கே கிடைக்கும்?",
        "expected_category": "other",
        "expected_indicator": "IND_10",
        "expected_officer": "R. Karpagam"
    },

    # --- Hindi Script (7 cases) ---
    {
        "id": "HI-01",
        "lang": "hi",
        "text": "वार्ड नंबर 3 में पिछले दो दिनों से पानी नहीं आ रहा है, नल सूखे पड़े हैं।",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "HI-02",
        "lang": "hi",
        "text": "सुबह के समय पानी का प्रेशर बहुत कम रहता है, जल आपूर्ति सुचारू की जाए।",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "HI-03",
        "lang": "hi",
        "text": "नल से गंदा और बदबूदार पानी आ रहा है, पीने लायक बिल्कुल नहीं है।",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "HI-04",
        "lang": "hi",
        "text": "मेन रोड के पास पाइपलाइन टूट गई है और बहुत सारा पानी बर्बाद हो रहा है, तुरंत लीकेज ठीक करें।",
        "expected_category": "leakage",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "HI-05",
        "lang": "hi",
        "text": "गांव के तालाब के फीडर नाले में बहुत गाद जम गई है और कचरे से नाला बंद है।",
        "expected_category": "pond_channel",
        "expected_indicator": "IND_04",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "HI-06",
        "lang": "hi",
        "text": "इस महीने का पानी का बिल 500 रुपये आया है जो बहुत ज्यादा है, रसीद भी नहीं मिली।",
        "expected_category": "billing",
        "expected_indicator": "IND_06",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "HI-07",
        "lang": "hi",
        "text": "जल जीवन मिशन के तहत नया नल कनेक्शन लेने के लिए आवेदन कैसे करें?",
        "expected_category": "other",
        "expected_indicator": "IND_10",
        "expected_officer": "R. Karpagam"
    },

    # --- Tanglish (Tamil in Latin Script) (7 cases) ---
    {
        "id": "TL-01",
        "lang": "tanglish",
        "text": "engal theruvula 3 naala thanni varala, water supply timing mathunga.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TL-02",
        "lang": "tanglish",
        "text": "kuzhaile pressure romba low ah irukku, water tanker anupunga.",
        "expected_category": "water_supply",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TL-03",
        "lang": "tanglish",
        "text": "thanni romba dirty ah varuthu, bad smell adikithu, kudikka mudiyala.",
        "expected_category": "quality",
        "expected_indicator": "IND_05",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TL-04",
        "lang": "tanglish",
        "text": "main road pipe udanjuduchu, fulla leak aagi road la thanni oduthu.",
        "expected_category": "leakage",
        "expected_indicator": "IND_02",
        "expected_officer": "S. Selvam"
    },
    {
        "id": "TL-05",
        "lang": "tanglish",
        "text": "periya kulam inlet vaikkal la weeds fulla moodirukku, blockage clear pannanum thoor vaara.",
        "expected_category": "pond_channel",
        "expected_indicator": "IND_04",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "TL-06",
        "lang": "tanglish",
        "text": "gpay la water bill kattiten aana receipt varala, bill jaasthi vanthurukku.",
        "expected_category": "billing",
        "expected_indicator": "IND_06",
        "expected_officer": "R. Karpagam"
    },
    {
        "id": "TL-07",
        "lang": "tanglish",
        "text": "pudhu connection venum apply panna gram sabha meeting eppo nadakkum?",
        "expected_category": "other",
        "expected_indicator": "IND_10",
        "expected_officer": "R. Karpagam"
    },
]

def test_benchmark_30_complaints_accuracy():
    """
    Validates that the offline keyword classifier achieves >= 85% accuracy
    on the 30 multilingual complaint test suite.
    """
    classifier = KeywordFallbackClassifier()
    total = len(BENCHMARK_30_COMPLAINTS)
    assert total == 30, f"Benchmark set must have 30 complaints, got {total}"

    correct = 0
    failures = []

    for item in BENCHMARK_30_COMPLAINTS:
        res: ClassificationResult = classifier.classify(item["text"])
        is_correct = (res.category == item["expected_category"])
        if is_correct:
            correct += 1
        else:
            failures.append({
                "id": item["id"],
                "lang": item["lang"],
                "text": item["text"],
                "expected": item["expected_category"],
                "got": res.category,
                "confidence": res.confidence,
                "keywords": res.detected_keywords
            })

    accuracy_pct = (correct / total) * 100.0
    print(f"\n[BENCHMARK ACCURACY] {correct}/{total} correct ({accuracy_pct:.1f}%)")

    if failures:
        print("\nFailures:")
        for f in failures:
            print(f"  - [{f['id']}] expected '{f['expected']}' but got '{f['got']}' (text: '{f['text'][:50]}...')")

    # Strict acceptance requirement: at least 85%
    assert accuracy_pct >= 85.0, f"Accuracy {accuracy_pct:.1f}% is below required 85%"


def test_indicator_linking_and_routing():
    """
    Validates that each classified complaint links to the correct PAI Theme 4 indicator
    and routes to the appropriate Panchayat Officer or Field Worker.
    """
    service = ComplaintClassifierService()
    for item in BENCHMARK_30_COMPLAINTS:
        res = service.classify(item["text"])
        assert res.linked_indicator_code == item["expected_indicator"]
        assert res.routed_officer_name == item["expected_officer"]
        assert res.confidence >= 0.50
        assert res.source == "offline_keyword"


def test_offline_fallback_resilience():
    """
    Validates that ComplaintClassifierService seamlessly falls back to offline keyword
    engine when LLM or Bhashini are specified but offline.
    """
    service = ComplaintClassifierService(primary_provider="llm")
    # Even though primary provider is 'llm', because API key is absent or offline,
    # it must fall back gracefully to offline_keyword and produce correct result.
    res = service.classify("pipe udanjuduchu thanni waste aaguthu leak")
    assert res.category == "leakage"
    assert res.source == "offline_keyword"
    assert res.linked_indicator_code == "IND_02"
    assert res.routed_officer_name == "S. Selvam"

    # Same for bhashini
    service_bhashini = ComplaintClassifierService(primary_provider="bhashini")
    res_b = service_bhashini.classify("குடிநீரில் புழுக்கள் மிதக்கின்றன அசுத்தமான தண்ணீர்")
    assert res_b.category == "quality"
    assert res_b.source == "offline_keyword"
    assert res_b.linked_indicator_code == "IND_05"
