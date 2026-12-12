"""Triage anı özellik fonksiyonu.

Eğitimde ve canlı serviste AYNI fonksiyon çalışır (plan: "tek zaman kesiti fonksiyonu").
Girdi, birimleri standartlaştırılmış bir triage kaydıdır (kanonik şema, aşağıda). Çıktı, modelin
beklediği sırada sayısal özellik tablosudur.

Kanonik şema (her alan boş olabilir):
    temp_c, heart_rate, resp_rate, spo2, sbp, dbp : float  (triage vitalleri, °C)
    pain               : float 0-10
    pain_unassessable  : bool   (ağrı değerlendirilemedi: bilinç bozukluğu, iletişim kurulamıyor)
    sex                : "E" | "K"
    arrival            : "ambulans" | "ayakta" | "diger"
    arrival_hour       : int 0-23
    complaints         : list[str]  (COMPLAINTS kimlikleri, birden çok olabilir)
    prior_visits_365, prior_visits_30, prior_admits_365, prior_critical_365 : int  (HBYS)
    days_since_last_visit : float (HBYS; ilk başvuruysa boş)
    med_count, med_anticoag, med_insulin, med_opioid, med_benzo, med_antihypertensive,
    med_diuretic, med_antiplatelet : int  (triage ÖNCESİ reçete geçmişi; HBYS / e-Reçete)

    age                : int 18-90 (90 = 90 ve üstü; MIMIC 89 üstünü maskelediği için modelde 90'da kesilir)

Yaş v1.3'te eklendi (MIMIC-IV hosp/patients). 18 yaş altı kapsam dışıdır (model.out_of_scope).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class Complaint:
    id: str
    tr: str          # arayüzde gösterilen Türkçe ad
    group: str       # arayüzde gruplama
    pattern: str     # MIMIC İngilizce serbest metni için eşleme (büyük harf)


# CEDIS benzeri yapılandırılmış şikâyet listesi. Türkiye'de triage formuna açılır liste olarak
# eklenebilir; böylece model serbest metne (İngilizce kısaltmalar) bağımlı kalmaz.
COMPLAINTS: list[Complaint] = [
    # --- Kardiyovasküler ---
    Complaint("gogus_agrisi", "Göğüs ağrısı", "Kardiyovasküler", r"CHEST PAIN|\bCP\b|C/P|CHEST PRESSURE|CHEST TIGHT|ANGINA|CHEST DISCOMFORT"),
    Complaint("gogus_agrisi_kardiyak", "Kardiyak özellikli göğüs ağrısı", "Kardiyovasküler", r"CARDIAC FEATURES|CARDIAC CHEST"),
    Complaint("stemi", "STEMI (EKG'de ST yükselmesi)", "Kardiyovasküler", r"(?<!N)STEMI|CODE STEMI"),
    Complaint("nstemi_troponin", "NSTEMI / troponin yüksekliği", "Kardiyovasküler", r"NSTEMI|TROPONIN|\bACS\b|\bTROP\b"),
    Complaint("anormal_ekg", "Anormal EKG", "Kardiyovasküler", r"EKG|ECG"),
    Complaint("carpinti", "Çarpıntı", "Kardiyovasküler", r"PALPITATION"),
    Complaint("tasikardi", "Taşikardi", "Kardiyovasküler", r"TACHYCARD|\bSVT\b|\bHR\b|HIGH HEART RATE"),
    Complaint("bradikardi", "Bradikardi / blok", "Kardiyovasküler", r"BRADYCARD|HEART BLOCK|LOW HEART RATE"),
    Complaint("atriyal_fibrilasyon", "Atriyal fibrilasyon", "Kardiyovasküler", r"ATRIAL FIB|\bAFIB\b|A-FIB|A FIB|\bRVR\b|FLUTTER"),
    Complaint("senkop", "Senkop (bayılma)", "Kardiyovasküler", r"(?<!PRE)(?<!NEAR )SYNCOPE|PASSED OUT|\bLOC\b|LOSS OF CONSCIOUSNESS"),
    Complaint("presenkop", "Bayılacak gibi olma / sersemlik", "Kardiyovasküler", r"PRESYNCOPE|NEAR SYNCOPE|LIGHTHEAD|LIGHT HEADED"),
    Complaint("hipertansiyon", "Yüksek tansiyon", "Kardiyovasküler", r"HYPERTENSI|\bHTN\b|ELEVATED BP|HIGH BP|HIGH BLOOD PRESSURE|ELEVATED BLOOD PRESSURE"),
    Complaint("hipotansiyon", "Düşük tansiyon", "Kardiyovasküler", r"HYPOTENSI|LOW BP|LOW BLOOD PRESSURE"),
    Complaint("kardiyak_arrest", "Kardiyak arrest sonrası", "Kardiyovasküler", r"CARDIAC ARREST|\bARREST\b|\bCPR\b|\bROSC\b|\bPEA\b|\bVFIB\b"),
    Complaint("bacak_sisligi", "Bacak şişliği / ödem", "Kardiyovasküler", r"LEG SWELLING|EDEMA|SWOLLEN LEG|LE SWELLING"),
    Complaint("dvt", "DVT şüphesi (baldır ağrısı/şişliği)", "Kardiyovasküler", r"\bDVT\b|CALF PAIN|CALF SWELLING|\bCLOT\b"),
    Complaint("pulmoner_emboli", "Pulmoner emboli şüphesi / D-dimer yüksek", "Kardiyovasküler", r"\bPE\b|D-DIMER|DDIMER|PULMONARY EMBOL"),
    Complaint("aort", "Aort anevrizması / diseksiyon", "Kardiyovasküler", r"\bAAA\b|DISSECTION|AORTIC"),
    Complaint("kalp_yetmezligi", "Kalp yetmezliği", "Kardiyovasküler", r"\bCHF\b|HEART FAILURE"),
    # --- Solunum ---
    Complaint("nefes_darligi", "Nefes darlığı", "Solunum", r"DYSPNEA(?! ON EXERTION)|\bSOB\b|SHORTNESS OF BREATH|DIFFICULTY BREATHING|TROUBLE BREATHING|BREATHING"),
    Complaint("efor_dispnesi", "Eforla nefes darlığı", "Solunum", r"DYSPNEA ON EXERTION|\bDOE\b"),
    Complaint("solunum_sikintisi", "Solunum sıkıntısı", "Solunum", r"RESPIRATORY DISTRESS|RESP DISTRESS|RESPIRATORY FAILURE"),
    Complaint("hipoksi", "Düşük oksijen (hipoksi)", "Solunum", r"HYPOXI|HYPOXEMI|LOW O2|DESAT|LOW OXYGEN"),
    Complaint("astim", "Astım atağı / hışıltı", "Solunum", r"ASTHMA|WHEEZ"),
    Complaint("koah", "KOAH alevlenmesi", "Solunum", r"COPD"),
    Complaint("oksuruk", "Öksürük", "Solunum", r"COUGH"),
    Complaint("pnomoni", "Pnömoni", "Solunum", r"PNEUMONIA|\bPNA\b"),
    Complaint("hemoptizi", "Kan tükürme", "Solunum", r"HEMOPTYSIS|COUGHING BLOOD|COUGHING UP BLOOD"),
    Complaint("pnomotoraks", "Pnömotoraks", "Solunum", r"PNEUMOTHORAX|\bPTX\b"),
    Complaint("grip_ust_solunum", "Grip benzeri / üst solunum yolu", "Solunum", r"\bILI\b|INFLUENZA|\bFLU\b|\bURI\b|CONGESTION|COLD SYMPTOMS|COVID|CORONAVIRUS"),
    Complaint("bogaz_agrisi", "Boğaz ağrısı", "Solunum", r"SORE THROAT|\bST\b|THROAT PAIN|PHARYNGITIS"),
    Complaint("yabanci_cisim", "Yabancı cisim / lokma takılması", "Solunum", r"FOREIGN BODY|FOOD BOLUS|\bFB\b|FOOD STUCK"),
    Complaint("yutma_guclugu", "Yutma güçlüğü", "Solunum", r"DIFFICULTY SWALLOWING|DYSPHAGIA|TROUBLE SWALLOWING"),
    # --- Enfeksiyon ---
    Complaint("ates", "Ateş", "Enfeksiyon", r"FEVER|FEBRILE"),
    Complaint("titreme", "Titreme", "Enfeksiyon", r"CHILLS|RIGORS"),
    Complaint("sepsis", "Sepsis şüphesi / kan kültürü pozitif", "Enfeksiyon", r"SEPSIS|SEPTIC|BLOOD CULTURE|BACTEREMIA|\bBCX\b"),
    Complaint("idrar_yolu_enf", "İdrar yolu enfeksiyonu / dizüri", "Enfeksiyon", r"\bUTI\b|DYSURIA|URINARY FREQUENCY|BURNING WITH URINATION"),
    Complaint("selulit", "Selülit / ciltte kızarıklık", "Enfeksiyon", r"CELLULITIS|REDNESS|ERYTHEMA"),
    Complaint("apse", "Apse", "Enfeksiyon", r"ABSCESS|\bBOIL\b|\bI&D\b"),
    Complaint("notropeni", "Nötropeni / kemoterapi hastası", "Enfeksiyon", r"NEUTROPEN|CHEMO|CANCER|ONCOLOG|TUMOR|METASTA|LYMPHOMA|LEUKEMIA|MALIGNAN"),
    # --- Gastrointestinal ---
    Complaint("karin_agrisi", "Karın ağrısı", "Gastrointestinal", r"\bABD\b|ABDOM|ABDO\b|STOMACH PAIN"),
    Complaint("epigastrik_agri", "Epigastrik ağrı", "Gastrointestinal", r"EPIGASTRIC"),
    Complaint("sag_alt_kadran", "Sağ alt kadran ağrısı / apandisit şüphesi", "Gastrointestinal", r"\bRLQ\b|APPENDIC|RIGHT LOWER QUADRANT"),
    Complaint("sag_ust_kadran", "Sağ üst kadran ağrısı / safra", "Gastrointestinal", r"\bRUQ\b|GALLBLADDER|CHOLECYST|BILIARY|GALLSTONE|CHOLANGITIS"),
    Complaint("sol_alt_kadran", "Sol alt kadran ağrısı / divertikülit", "Gastrointestinal", r"\bLLQ\b|DIVERTIC"),
    Complaint("alt_karin", "Alt karın / suprapubik ağrı", "Gastrointestinal", r"LOWER ABD|LOWER ABDOM|SUPRAPUBIC"),
    Complaint("karin_sisligi", "Karında şişlik / asit", "Gastrointestinal", r"DISTENTION|DISTENSION|BLOATING|ASCITES|PARACENTESIS"),
    Complaint("bagirsak_tikanikligi", "Bağırsak tıkanıklığı", "Gastrointestinal", r"\bSBO\b|OBSTRUCTION|ILEUS"),
    Complaint("pankreatit", "Pankreatit", "Gastrointestinal", r"PANCREATITIS"),
    Complaint("bulanti_kusma", "Bulantı / kusma", "Gastrointestinal", r"N/V|NAUSEA|VOMIT|EMESIS(?!.*COFFEE)"),
    Complaint("ishal", "İshal", "Gastrointestinal", r"DIARRHEA|N/V/D"),
    Complaint("kabizlik", "Kabızlık", "Gastrointestinal", r"CONSTIPATION"),
    Complaint("rektal_kanama", "Rektal kanama (taze kan)", "Gastrointestinal", r"BRBPR|RECTAL BLEED|BLOODY STOOL|HEMATOCHEZIA|BLOOD IN STOOL"),
    Complaint("melena", "Melena (siyah dışkı)", "Gastrointestinal", r"MELENA|BLACK STOOL|DARK STOOL"),
    Complaint("hematemez", "Kanlı / kahve telvesi kusma", "Gastrointestinal", r"HEMATEMESIS|COFFEE GROUND|VOMITING BLOOD"),
    Complaint("gis_kanama", "GİS kanama", "Gastrointestinal", r"GI BLEED|\bGIB\b|\bUGIB\b|\bLGIB\b"),
    Complaint("sarilik_karaciger", "Sarılık / karaciğer hastalığı", "Gastrointestinal", r"JAUNDICE|\bLFT|LIVER|CIRRHOSIS|HEPATIC|BILIRUBIN"),
    Complaint("rektal_agri", "Rektal / anal ağrı", "Gastrointestinal", r"RECTAL PAIN|HEMORRHOID|ANAL|PERIANAL|PERIRECTAL"),
    Complaint("beslenme_tupu", "Beslenme tüpü (PEG/G-tüp) sorunu", "Gastrointestinal", r"G-?TUBE|\bPEG\b|J-?TUBE|FEEDING TUBE|NG TUBE"),
    Complaint("fitik", "Fıtık / kasık şişliği", "Gastrointestinal", r"HERNIA|INGUINAL"),
    # --- Nörolojik ---
    Complaint("bas_agrisi", "Baş ağrısı", "Nörolojik", r"HEADACHE|\bHA\b|H/A|MIGRAINE"),
    Complaint("inme", "İnme / GİA şüphesi", "Nörolojik", r"\bCVA\b|STROKE|\bTIA\b"),
    Complaint("konusma_bozuklugu", "Konuşma bozukluğu", "Nörolojik", r"SLURRED|APHASIA|SPEECH|DYSARTHRIA|WORD FINDING"),
    Complaint("yuz_felci", "Yüzde kayma", "Nörolojik", r"FACIAL DROOP|FACE DROOP"),
    Complaint("tek_tarafli_gucsuzluk", "Tek taraflı güçsüzlük", "Nörolojik", r"\b[LR] WEAKNESS|(LEFT|RIGHT)[ -]?SIDED WEAKNESS|ARM WEAKNESS|LEG WEAKNESS|HEMIPARESIS|\b[LR] SIDED WEAKNESS"),
    Complaint("uyusma", "Uyuşma / karıncalanma", "Nörolojik", r"NUMBNESS|NUMB\b|TINGLING|PARESTHESIA"),
    Complaint("gorme_bozuklugu", "Görme bozukluğu", "Nörolojik", r"VISUAL|VISION|DIPLOPIA|BLURRY|BLURRED"),
    Complaint("bilinc_degisikligi", "Bilinç değişikliği", "Nörolojik", r"ALTERED MENTAL|\bAMS\b|MENTAL STATUS|MS CHANGE|\bAMS/"),
    Complaint("konfuzyon", "Konfüzyon / oryantasyon bozukluğu", "Nörolojik", r"CONFUS|DISORIENT|DELIRI"),
    Complaint("letarji", "Letarji / uykuya meyil", "Nörolojik", r"LETHARG|SOMNOLEN|DROWSY|SLEEPY"),
    Complaint("yanitsiz", "Yanıtsız / yerde bulunmuş", "Nörolojik", r"UNRESPONSIVE|FOUND DOWN|OBTUND|UNCONSCIOUS"),
    Complaint("nobet", "Nöbet", "Nörolojik", r"SEIZURE|\bSZ\b|CONVULS"),
    Complaint("bas_donmesi", "Baş dönmesi", "Nörolojik", r"DIZZ"),
    Complaint("vertigo", "Vertigo", "Nörolojik", r"VERTIGO"),
    Complaint("yuruyememe", "Yürüyememe / denge bozukluğu", "Nörolojik", r"UNSTEADY|GAIT|ATAXIA|UNABLE TO AMBULATE|DIFFICULTY WALKING|CANT WALK|CAN'T WALK"),
    Complaint("kafa_ici_kanama", "Bilinen kafa içi kanama", "Nörolojik", r"\bICH\b|\bSDH\b|\bSAH\b|HEAD BLEED|SUBDURAL|INTRACRANIAL|BRAIN BLEED|\bIPH\b|HEMORRHAGE"),
    Complaint("tremor", "Titreme (tremor)", "Nörolojik", r"TREMOR|SHAKING|SHAKY"),
    Complaint("anormal_goruntuleme", "Anormal görüntüleme ile sevk", "Nörolojik", r"ABNORMAL CT|ABNORMAL MRI|ABNL CT|ABNL MRI|\bMASS\b|LESION|ABNORMAL IMAGING|ABNORMAL X|ABNORMAL CXR|ABNORMAL US"),
    # --- Genel / metabolik ---
    Complaint("halsizlik", "Halsizlik / güçsüzlük", "Genel", r"WEAKNESS"),
    Complaint("yorgunluk", "Yorgunluk / kırgınlık", "Genel", r"FATIGUE|MALAISE|TIRED"),
    Complaint("genel_durum_bozuklugu", "Genel durum bozukluğu / evde bakılamıyor", "Genel", r"FAILURE TO THRIVE|\bFTT\b|DEBILITY|DECLINE"),
    Complaint("dehidratasyon", "Sıvı alamama / dehidratasyon", "Genel", r"DEHYDRAT|POOR PO|DECREASED PO|POOR INTAKE"),
    Complaint("anormal_lab", "Anormal laboratuvar ile sevk", "Genel", r"ABNORMAL LAB|ABNL LAB|ABNORMAL BLOOD|LAB ABNORMAL|LAB VALUE"),
    Complaint("anemi", "Anemi / düşük hemoglobin", "Genel", r"ANEMIA|LOW HGB|LOW HCT|LOW H/H|HEMOGLOBIN|\bHGB\b|TRANSFUSION"),
    Complaint("hiperkalemi", "Hiperkalemi", "Genel", r"HYPERKALEMIA|HIGH POTASSIUM|ELEVATED K\b|HIGH K\b"),
    Complaint("elektrolit", "Diğer elektrolit bozukluğu", "Genel", r"HYPONATREMIA|HYPOKALEMIA|SODIUM|POTASSIUM|HYPERCALCEMIA|ELECTROLYTE|MAGNESIUM|\bNA\b"),
    Complaint("bobrek", "Böbrek yetmezliği / diyaliz", "Genel", r"\bAKI\b|CREATININE|\bCR\b|RENAL FAILURE|KIDNEY FAILURE|DIALYSIS|\bHD\b|FISTULA|\bARF\b|\bESRD\b"),
    Complaint("hiperglisemi", "Hiperglisemi / DKA", "Genel", r"HYPERGLYC|\bDKA\b|HIGH BLOOD SUGAR|HIGH GLUCOSE|ELEVATED GLUCOSE|ELEVATED BS|HIGH BS"),
    Complaint("hipoglisemi", "Hipoglisemi", "Genel", r"HYPOGLYC|LOW BLOOD SUGAR|LOW GLUCOSE|LOW BS"),
    Complaint("kanama_pihtilasma", "Pıhtılaşma / INR / trombosit sorunu", "Genel", r"\bINR\b|COAGUL|THROMBOCYTOP|PLATELET|SUPRATHERAPEUTIC"),
    Complaint("orak_hucre", "Orak hücre krizi", "Genel", r"SICKLE"),
    Complaint("ameliyat_sonrasi", "Ameliyat sonrası sorun", "Genel", r"POST ?-?OP|S/P SURGERY|SURGICAL|DEHISC|POSTOPERATIVE"),
    Complaint("transfer", "Başka kurumdan sevk", "Genel", r"TRANSFER|\bOSH\b"),
    # --- Travma ---
    Complaint("dusme", "Düşme", "Travma", r"FALL"),
    Complaint("trafik_kazasi", "Araç içi trafik kazası / motosiklet / bisiklet", "Travma", r"\bMVC\b|\bMVA\b|MOTOR VEHICLE|MOTORCYCLE|BICYCLE|\bBIKE\b|\bMCC\b|CAR ACCIDENT"),
    Complaint("yaya_carpmasi", "Araç çarpması (yaya)", "Travma", r"PED STRUCK|PEDESTRIAN|STRUCK BY"),
    Complaint("kafa_travmasi", "Kafa travması", "Travma", r"HEAD INJURY|HEAD LAC|HEAD STRIKE|HEAD TRAUMA|HIT HEAD|HEAD INJ"),
    Complaint("darp", "Darp", "Travma", r"ASSAULT"),
    Complaint("delici_yaralanma", "Bıçak / ateşli silah yaralanması", "Travma", r"STAB|\bGSW\b|GUNSHOT|PENETRATING"),
    Complaint("kalca_kirigi", "Kalça kırığı şüphesi", "Travma", r"HIP FRACTURE|HIP FX|FEMUR FRACTURE|FEMUR FX"),
    Complaint("kirik", "Kırık şüphesi", "Travma", r"FRACTURE|\bFX\b"),
    Complaint("omurga_travmasi", "Omurga / boyun travması", "Travma", r"SPINE|C-SPINE|NECK INJURY|BACK INJURY|CORD"),
    Complaint("ekstremite_yaralanma", "Kol / bacak yaralanması, burkulma", "Travma", r"(ANKLE|KNEE|FOOT|HAND|WRIST|SHOULDER|ARM|LEG|ELBOW|FINGER|THUMB|TOE|HIP|EXTREMITY) INJURY|SPRAIN|DISLOCAT"),
    Complaint("kesi", "Kesi", "Travma", r"\bLAC\b|LACERATION"),
    Complaint("yara", "Yara", "Travma", r"WOUND"),
    Complaint("isirik", "Isırık / sokma", "Travma", r"BITE|STING"),
    Complaint("yanik", "Yanık", "Travma", r"BURN"),
    Complaint("yuz_travmasi", "Yüz travması", "Travma", r"FACIAL INJURY|FACE INJURY|NASAL INJURY|NOSE INJURY|FACIAL TRAUMA|NASAL FX"),
    Complaint("gogus_travmasi", "Göğüs duvarı / kaburga ağrısı", "Travma", r"RIB|CHEST WALL"),
    # --- Kas-iskelet ---
    Complaint("sirt_agrisi", "Sırt / bel ağrısı", "Kas-iskelet", r"BACK PAIN|\bLBP\b|SCIATICA"),
    Complaint("boyun_agrisi", "Boyun ağrısı", "Kas-iskelet", r"NECK PAIN"),
    Complaint("kalca_agrisi", "Kalça ağrısı", "Kas-iskelet", r"HIP PAIN"),
    Complaint("diz_agrisi", "Diz ağrısı", "Kas-iskelet", r"KNEE PAIN"),
    Complaint("bacak_agrisi", "Bacak ağrısı", "Kas-iskelet", r"LEG PAIN|THIGH|LOWER EXTREMITY PAIN|\bLE PAIN"),
    Complaint("ayak_agrisi", "Ayak / ayak bileği ağrısı", "Kas-iskelet", r"FOOT PAIN|ANKLE PAIN|TOE PAIN|HEEL|FOOT SWELLING|ANKLE SWELLING"),
    Complaint("kol_omuz_agrisi", "Kol / omuz / dirsek ağrısı", "Kas-iskelet", r"ARM PAIN|SHOULDER PAIN|ELBOW PAIN|UPPER EXTREMITY PAIN|ARM SWELLING"),
    Complaint("el_agrisi", "El / el bileği / parmak ağrısı", "Kas-iskelet", r"HAND PAIN|WRIST PAIN|FINGER PAIN|THUMB PAIN|HAND SWELLING|FINGER SWELLING"),
    Complaint("yaygin_agri", "Yaygın vücut ağrısı", "Kas-iskelet", r"BODY PAIN|BODY ACHE|MYALGIA|GENERALIZED PAIN|^PAIN$|DIFFUSE PAIN"),
    Complaint("eklem", "Eklem şişliği / gut", "Kas-iskelet", r"JOINT|GOUT"),
    # --- Ürogenital ---
    Complaint("yan_agrisi", "Yan ağrısı", "Ürogenital", r"FLANK"),
    Complaint("bobrek_tasi", "Böbrek taşı", "Ürogenital", r"KIDNEY STONE|RENAL COLIC|NEPHROLITH|RENAL STONE|\bSTONE\b"),
    Complaint("hematuri", "İdrarda kan", "Ürogenital", r"HEMATURIA|BLOOD IN URINE"),
    Complaint("idrar_retansiyonu", "İdrar yapamama / sonda sorunu", "Ürogenital", r"URINARY RETENTION|UNABLE TO VOID|RETENTION|FOLEY|CATHETER"),
    Complaint("testis_penis", "Testis / penis / kasık ağrısı", "Ürogenital", r"TESTIC|SCROT|PENILE|PENIS|GROIN"),
    Complaint("vajinal_kanama", "Vajinal kanama", "Ürogenital", r"VAGINAL BLEED|\bVB\b|MENORRHAGIA"),
    Complaint("gebelik", "Gebelikle ilgili şikâyet", "Ürogenital", r"PREGNAN|LABOR|\bIUP\b|ECTOPIC|MISCARRIAGE|\bSAB\b|CONTRACTIONS"),
    Complaint("jinekolojik", "Diğer jinekolojik / meme", "Ürogenital", r"VAGINAL(?! BLEED)|PELVIC|OVARIAN|BREAST|VULVAR"),
    # --- Deri / alerji ---
    Complaint("alerjik_reaksiyon", "Alerjik reaksiyon / anafilaksi", "Deri-alerji", r"ALLERG|ANAPHYLA|HIVES|URTICARIA"),
    Complaint("anjiyoodem", "Yüz / dudak / dil şişliği", "Deri-alerji", r"FACIAL SWELLING|LIP SWELLING|TONGUE SWELLING|ANGIOEDEMA|THROAT SWELLING|FACE SWELLING|MOUTH SWELLING"),
    Complaint("dokuntu", "Döküntü / kaşıntı", "Deri-alerji", r"RASH|ITCH|PRURITUS|BLISTER|LESIONS"),
    # --- Baş-boyun ---
    Complaint("goz", "Göz şikâyeti", "Baş-boyun", r"\bEYE\b|EYES"),
    Complaint("kulak", "Kulak şikâyeti", "Baş-boyun", r"\bEAR\b|HEARING|OTALGIA"),
    Complaint("dis_cene", "Diş / çene ağrısı", "Baş-boyun", r"DENTAL|TOOTH|JAW"),
    Complaint("burun_kanamasi", "Burun kanaması", "Baş-boyun", r"EPISTAXIS|NOSE ?BLEED"),
    Complaint("yuz_boyun", "Yüz / boyun / ağız şikâyeti", "Baş-boyun", r"NECK SWELLING|FACIAL PAIN|SINUS|MOUTH|LIP\b|TONGUE|FACIAL NUMBNESS"),
    # --- Psikiyatri / madde ---
    Complaint("intihar", "İntihar düşüncesi / girişimi", "Psikiyatri", r"\bSI\b|SUICID|SELF HARM|DELIBERATE|SELF-HARM|CUTTING"),
    Complaint("depresyon", "Depresyon", "Psikiyatri", r"DEPRESS"),
    Complaint("anksiyete", "Anksiyete / panik", "Psikiyatri", r"ANXIETY|PANIC"),
    Complaint("psikoz", "Psikoz / halüsinasyon", "Psikiyatri", r"PSYCHOS|HALLUCINAT|PARANOI|DELUSION|BIZARRE|MANIA|MANIC"),
    Complaint("ajitasyon", "Ajitasyon / saldırgan davranış", "Psikiyatri", r"AGITAT|AGGRESS|VIOLENT|COMBATIVE|BEHAVIOR"),
    Complaint("psikiyatrik_degerlendirme", "Psikiyatrik değerlendirme / gözaltı", "Psikiyatri", r"PSYCH|\bHI\b|HOMICIDAL|SECTION 12|\bEDP\b"),
    Complaint("alkol", "Alkol entoksikasyonu", "Psikiyatri", r"ETOH|ALCOHOL|INTOX|DRUNK"),
    Complaint("yoksunluk", "Yoksunluk / detoks talebi", "Psikiyatri", r"WITHDRAWAL|DETOX|\bDTS\b"),
    Complaint("zehirlenme", "Zehirlenme / aşırı doz", "Psikiyatri", r"OVERDOSE|\bOD\b|INGESTION|POISON|TOXIC"),
    Complaint("madde_kullanimi", "Madde kullanımı", "Psikiyatri", r"SUBSTANCE|HEROIN|COCAINE|OPIOID|DRUG USE|\bIVDU\b|\bIVDA\b"),
    # --- Diğer ---
    Complaint("kontrol", "Kontrol / reçete / pansuman", "Diğer", r"MED REFILL|SUTURE REMOVAL|RABIES|WOUND CHECK|DRESSING|RECHECK|FOLLOW UP|\bF/U\b|REFILL|STAPLE"),
    Complaint("degerlendirme", "Genel değerlendirme isteği", "Diğer", r"EVAL\b|EVALUATION"),
    Complaint("cihaz_kateter", "Kateter / port / dren / cihaz sorunu", "Diğer", r"PICC|\bPORT\b|DRAIN|TRACH|STENT|PACEMAKER|DEVICE|\bLINE\b|\bICD\b"),
    Complaint("igne_maruziyet", "İğne batması / maruziyet", "Diğer", r"NEEDLESTICK|NEEDLE STICK|EXPOSURE"),
    Complaint("uykusuzluk", "Uykusuzluk", "Diğer", r"INSOMNIA"),
]
COMPLAINT_IDS = [c.id for c in COMPLAINTS]
_COMPILED = [(c.id, re.compile(c.pattern)) for c in COMPLAINTS]


def map_complaint_text(text: str | float | None) -> list[str]:
    """MIMIC İngilizce serbest şikâyet metnini yapılandırılmış kategorilere eşler (çok etiketli)."""
    if not isinstance(text, str) or not text.strip():
        return []
    t = text.upper()
    return [cid for cid, rx in _COMPILED if rx.search(t)]


VITAL_RANGES = {  # fizyolojik aralık dışı = ölçüm hatası, boş sayılır
    "temp_c": (32.0, 43.5),
    "heart_rate": (20, 250),
    "resp_rate": (4, 60),
    "spo2": (50, 100),
    "sbp": (50, 300),
    "dbp": (20, 200),
    "pain": (0, 10),
}

MED_FIELDS = ["med_count", "med_anticoag", "med_insulin", "med_opioid", "med_benzo",
              "med_antihypertensive", "med_diuretic", "med_antiplatelet"]
from .comorbidity import DX_FIELDS  # noqa: E402

COMORB_FIELDS = DX_FIELDS + ["dx_grup_sayisi", "dx_gecmis_var"]
HISTORY_FIELDS = ["prior_visits_365", "prior_visits_30", "prior_admits_365", "prior_critical_365",
                  "days_since_last_visit"]

BASE_NUMERIC = ["temp_c", "heart_rate", "resp_rate", "spo2", "sbp", "dbp", "pain"]
DERIVED = ["shock_index", "pulse_pressure", "map", "spo2_lt92", "n_missing_vitals", "pain_unassessable",
           "fever", "hypothermia", "tachypnea"]
CONTEXT = ["age", "male", "arrival_ambulance", "arrival_other", "hour_sin", "hour_cos", "night"]

FEATURES: list[str] = (BASE_NUMERIC + DERIVED + CONTEXT + HISTORY_FIELDS + MED_FIELDS + COMORB_FIELDS
                       + [f"cc_{c}" for c in COMPLAINT_IDS] + ["cc_count", "cc_none"])

# Türkçe, klinik dille özellik adları (SHAP gerekçeleri için)
FEATURE_LABELS_TR: dict[str, str] = {
    "temp_c": "Ateş", "heart_rate": "Nabız", "resp_rate": "Solunum sayısı", "spo2": "SpO₂",
    "sbp": "Sistolik KB", "dbp": "Diyastolik KB", "pain": "Ağrı skoru",
    "shock_index": "Şok indeksi", "pulse_pressure": "Nabız basıncı", "map": "Ortalama arter basıncı",
    "spo2_lt92": "SpO₂ < 92", "n_missing_vitals": "Eksik vital sayısı",
    "pain_unassessable": "Ağrı değerlendirilemedi", "fever": "Ateş ≥ 38 °C", "hypothermia": "Hipotermi",
    "tachypnea": "Takipne", "age": "Yaş", "male": "Cinsiyet", "arrival_ambulance": "Ambulansla geliş",
    "arrival_other": "Diğer geliş şekli", "hour_sin": "Geliş saati", "hour_cos": "Geliş saati",
    "night": "Gece başvurusu",
    "prior_visits_365": "Son 12 ayda acil başvuru", "prior_visits_30": "Son 30 günde acil başvuru",
    "prior_admits_365": "Son 12 ayda hastane yatışı", "prior_critical_365": "Son 12 ayda kritik olay",
    "days_since_last_visit": "Son başvurudan bu yana gün",
    "med_count": "Kullandığı ilaç sayısı", "med_anticoag": "Antikoagülan kullanımı",
    "med_insulin": "İnsülin kullanımı", "med_opioid": "Opioid kullanımı", "med_benzo": "Benzodiazepin kullanımı",
    "med_antihypertensive": "Antihipertansif kullanımı", "med_diuretic": "Diüretik kullanımı",
    "med_antiplatelet": "Antiagregan kullanımı",
    "cc_count": "Şikâyet sayısı", "cc_none": "Şikâyet seçilmedi",
}
FEATURE_LABELS_TR.update({f"cc_{c.id}": f"Şikâyet: {c.tr}" for c in COMPLAINTS})
COMORB_LABELS_TR = {
    "dx_kalp_yetmezligi": "Kalp yetmezliği", "dx_aritmi": "Ritim bozukluğu", "dx_koroner": "Koroner arter hastalığı",
    "dx_serebrovaskuler": "Geçirilmiş inme/serebrovasküler hastalık", "dx_hipertansiyon": "Hipertansiyon",
    "dx_diyabet": "Diyabet", "dx_kronik_bobrek": "Kronik böbrek hastalığı", "dx_koah_astim": "KOAH / astım / kronik solunum yetmezliği",
    "dx_karaciger": "Kronik karaciğer hastalığı", "dx_kanser": "Kanser", "dx_metastaz": "Metastatik kanser",
    "dx_demans": "Demans", "dx_tromboemboli": "Geçirilmiş DVT / pulmoner emboli", "dx_anemi": "Anemi",
    "dx_alkol_madde": "Alkol / madde kullanım bozukluğu", "dx_psikoz_duygudurum": "Psikotik / duygudurum bozukluğu",
    "dx_sepsis": "Geçirilmiş sepsis", "dx_immun": "Bağışıklık yetmezliği / organ nakli",
}
FEATURE_LABELS_TR.update({k: f"Önceki tanı: {v}" for k, v in COMORB_LABELS_TR.items()})
FEATURE_LABELS_TR.update({"dx_grup_sayisi": "Kronik hastalık sayısı", "dx_gecmis_var": "Önceki tanı kaydı"})

# Bu özellikler aynı klinik kavramın parçaları; gerekçe gösterilirken toplanır.
FEATURE_GROUPS: dict[str, str] = {"hour_sin": "geliş_saati", "hour_cos": "geliş_saati", "night": "geliş_saati"}


def _num(df: pd.DataFrame, col: str) -> pd.Series:
    if col not in df:
        return pd.Series(np.nan, index=df.index, dtype=float)
    return pd.to_numeric(df[col], errors="coerce").astype(float)


def clean_vitals(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for c, (lo, hi) in VITAL_RANGES.items():
        s = _num(df, c)
        out[c] = s.where(s.between(lo, hi))
    return out


def make_features(records: pd.DataFrame | list[dict]) -> pd.DataFrame:
    """Kanonik triage kayıtlarından model özellik tablosu üretir (sütun sırası FEATURES)."""
    df = pd.DataFrame(records) if not isinstance(records, pd.DataFrame) else records
    df = df.reset_index(drop=True)
    X = clean_vitals(df)

    X["shock_index"] = X.heart_rate / X.sbp
    X["pulse_pressure"] = X.sbp - X.dbp
    X["map"] = (X.sbp + 2 * X.dbp) / 3
    X["spo2_lt92"] = np.where(X.spo2.isna(), np.nan, (X.spo2 < 92).astype(float))
    X["n_missing_vitals"] = X[["temp_c", "heart_rate", "resp_rate", "spo2", "sbp", "dbp"]].isna().sum(axis=1).astype(float)
    pu = df["pain_unassessable"] if "pain_unassessable" in df else pd.Series(False, index=df.index)
    X["pain_unassessable"] = pu.fillna(False).astype(bool).astype(float)
    X["fever"] = np.where(X.temp_c.isna(), np.nan, (X.temp_c >= 38.0).astype(float))
    X["hypothermia"] = np.where(X.temp_c.isna(), np.nan, (X.temp_c < 35.5).astype(float))
    X["tachypnea"] = np.where(X.resp_rate.isna(), np.nan, (X.resp_rate >= 22).astype(float))

    age = _num(df, "age")
    X["age"] = age.where(age.between(18, 120)).clip(upper=90)
    sex = df["sex"] if "sex" in df else pd.Series(None, index=df.index)
    X["male"] = np.where(sex.isna(), np.nan, (sex == "E").astype(float))
    arr = df["arrival"] if "arrival" in df else pd.Series("diger", index=df.index)
    X["arrival_ambulance"] = (arr == "ambulans").astype(float)
    X["arrival_other"] = (~arr.isin(["ambulans", "ayakta"])).astype(float)
    hour = _num(df, "arrival_hour")
    X["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    X["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    X["night"] = np.where(hour.isna(), np.nan, ((hour >= 23) | (hour < 7)).astype(float))

    for c in HISTORY_FIELDS:
        X[c] = _num(df, c)
    for c in ["prior_visits_365", "prior_visits_30", "prior_admits_365", "prior_critical_365"]:
        X[c] = X[c].fillna(0)
    for c in MED_FIELDS:
        X[c] = _num(df, c)  # boş = reçete geçmişi bilinmiyor (model eksikliği ayrıca öğrenir)
    for c in DX_FIELDS:
        X[c] = _num(df, c).fillna(0)
    X["dx_grup_sayisi"] = X[[c for c in DX_FIELDS if c != "dx_metastaz"]].sum(axis=1)
    X["dx_gecmis_var"] = _num(df, "dx_gecmis_var").fillna(0)
    X["dx_gecmis_var"] = np.maximum(X["dx_gecmis_var"], (X["dx_grup_sayisi"] > 0).astype(float))

    comp = df["complaints"] if "complaints" in df else pd.Series([[]] * len(df), index=df.index)
    comp = comp.apply(lambda v: list(v) if isinstance(v, (list, tuple, set, np.ndarray)) else [])
    pos = {cid: i for i, cid in enumerate(COMPLAINT_IDS)}
    M = np.zeros((len(df), len(COMPLAINT_IDS)), dtype=float)
    for r, v in enumerate(comp):
        for cid in v:
            if cid in pos:
                M[r, pos[cid]] = 1.0
    C = pd.DataFrame(M, columns=[f"cc_{c}" for c in COMPLAINT_IDS], index=X.index)
    C["cc_count"] = M.sum(axis=1)
    C["cc_none"] = (C.cc_count == 0).astype(float)
    X = pd.concat([X, C], axis=1)
    return X[FEATURES].astype(float)
