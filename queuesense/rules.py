import re

def clean_vitals(record):
    def number(key):
        try:
            value = record.get(key)
            return float(value) if value not in ('', None) else None
        except (ValueError, TypeError):
            return None
    values = {k: number(k) for k in ['bp_systolic','bp_diastolic','pulse_bpm','temp_c','spo2_pct']}
    if values['bp_systolic'] is not None and not 20 <= values['bp_systolic'] <= 260: values['bp_systolic'] = None
    if values['bp_diastolic'] is not None and not 20 <= values['bp_diastolic'] <= 160: values['bp_diastolic'] = None
    if values['bp_systolic'] == 0 or values['bp_diastolic'] == 0: values['bp_systolic'] = values['bp_diastolic'] = None
    if values['pulse_bpm'] is not None and not 25 <= values['pulse_bpm'] <= 250: values['pulse_bpm'] = None
    if values['temp_c'] is not None:
        if 86 <= values['temp_c'] <= 113: values['temp_c'] = (values['temp_c'] - 32) * 5 / 9
        elif not 30 <= values['temp_c'] <= 45: values['temp_c'] = None
    if values['spo2_pct'] is not None and not 50 <= values['spo2_pct'] <= 100: values['spo2_pct'] = None
    return values

KEYWORDS = {
 'RF_CHEST_PAIN_CARDIAC': r'chest pain|chest pressure|seene mein dard|chhati.*dard|pasina.*ghabrahat',
 'RF_STROKE_SIGNS': r'face droop|one.side weakness|slurred speech|bol nahi.*p[aá]a|lakwa',
 'RF_RESP_DISTRESS': r'cannot breathe|difficulty breathing|saans.*(phool|nahi)|struggling to breathe|chest indrawing',
 'RF_ALTERED_SENSORIUM': r'confus|drowsy|unresponsive|not recognising|behosh|hosh nahi',
 'RF_SEIZURE': r'seizure|convulsion|fit |fits|daura|mirgi ka daura',
 'RF_SEVERE_BLEEDING': r'vomit.*blood|blood.*vomit|black stool|tarry stool|khun ki ulti',
 'RF_PREGNANCY_BLEEDING': r'pregnan.*bleed|bleed.*pregnan|pregnancy.*spotting',
 'RF_POISONING': r'poison|pesticide|rat poison|kerosene|overdose|zehar|tablet.*zyada',
 'RF_SNAKEBITE': r'snake.?bite|saanp.*(kaat|bite)', 'RF_SCORPION_STING': r'scorpion|bichhu',
 'RF_HIGH_FEVER_INFANT': r'__INFANT_FEVER__', 'RF_MENINGITIS_SIGNS': r'fever.*neck stiffness|bukhar.*gardan.*akad|fever.*confus',
 'RF_DENGUE_WARNING': r'dengue.*(bleed|vomit|abdominal pain|gidd)|fever.*(bleed gums|persistent vomiting)',
 'RF_ANAPHYLAXIS': r'(lip|tongue|face).*swelling|allerg.*(breath|swelling)',
 'RF_DKA_SIGNS': r'diabet.*(vomit|abdominal pain|deep breathing)|sugar.*(vomit|pet dard)',
 'RF_HYPOGLYCAEMIA': r'low sugar|hypoglyc|diabet.*(sweat|shak|confus)',
 'RF_HEAT_STROKE': r'heat stroke|sun stroke|garmi.*behosh',
 'RF_ACUTE_ABDOMEN': r'severe abdominal pain|hard.*belly|pet.*bahut dard|stomach.*distend',
 'RF_THUNDERCLAP_HEADACHE': r'worst.*headache|sudden severe headache|achanak.*tez.*sir dard',
 'RF_TESTICULAR_TORSION': r'testicular.*pain|testis.*pain',
 'RF_EYE_EMERGENCY': r'chemical.*eye|lime.*eye|sudden.*vision loss|suddenly.*cannot see',
 'RF_BURNS_MAJOR': r'large burn|face burn|chest burn|burn.*breathing'
}

def assess(record):
    text = ' '.join(str(record.get(k) or '') for k in ['chief_complaint','known_conditions','current_medications']).lower()
    v = clean_vitals(record)
    try: age = max(0, min(120, int(float(record.get('age_years') or 0))))
    except (ValueError, TypeError): age = 0
    try: months = float(record.get('age_months') or 999)
    except (ValueError, TypeError): months = 999
    infant = age == 0 and months < 3
    flags = [code for code, pattern in KEYWORDS.items() if re.search(pattern, text, re.I)]
    if infant and v['temp_c'] is not None and v['temp_c'] >= 38: flags.append('RF_HIGH_FEVER_INFANT')
    level, reasons = None, []
    if v['spo2_pct'] is not None and v['spo2_pct'] < 85: level = 1; reasons.append('SpO2 below 85%')
    elif v['bp_systolic'] is not None and age >= 10 and v['bp_systolic'] < 80: level = 1; reasons.append('systolic BP below 80')
    if level is None and infant and v['temp_c'] is not None and v['temp_c'] < 36: level = 2; reasons.append('infant temperature below 36°C')
    if level is None and flags: level = 2; reasons.append('red-flag symptom detected')
    if level is None:
        if v['spo2_pct'] is not None and v['spo2_pct'] < 92: level = 2; reasons.append('SpO2 below 92%')
        elif v['temp_c'] is not None and v['temp_c'] <= 35: level = 2; reasons.append('temperature at or below 35°C')
        elif v['pulse_bpm'] is not None and ((age >= 16 and (v['pulse_bpm'] >= 131 or v['pulse_bpm'] <= 40)) or (8 <= age < 16 and (v['pulse_bpm'] > 120 or v['pulse_bpm'] <= 40)) or (age < 3 and v['pulse_bpm'] > 180) or (3 <= age < 8 and v['pulse_bpm'] > 140)): level = 2; reasons.append('pulse in danger zone')
        elif v['bp_systolic'] is not None and age >= 10 and v['bp_systolic'] <= 90: level = 2; reasons.append('systolic BP at or below 90')
        elif infant and v['temp_c'] is not None and v['temp_c'] >= 38: level = 2; reasons.append('fever in infant under 3 months')
        elif str(record.get('pregnant','')).upper() == 'Y' and ((v['bp_systolic'] or 0) >= 160 or (v['bp_diastolic'] or 0) >= 110): level = 2; reasons.append('severe pregnancy blood pressure')
    if level is None and v['spo2_pct'] is not None and v['spo2_pct'] <= 93: level = 3; reasons.append('amber oxygen saturation')
    if level is None and v['temp_c'] is not None and v['temp_c'] >= 39.1: level = 3; reasons.append('high fever')
    if level is None and age >= 16 and v['pulse_bpm'] is not None and 111 <= v['pulse_bpm'] <= 130: level = 3; reasons.append('amber pulse')
    complaint = str(record.get('chief_complaint') or '').strip().lower()
    usable = sum(value is not None for value in v.values())
    no_complaint = complaint in ('','-','?','doctor ko dikhana hai','nil','nan') or len(complaint) < 3
    return {'level': level, 'flags': sorted(set(flags)), 'vitals': v, 'reasons': reasons, 'abstain': no_complaint and usable <= 1, 'usable_vitals': usable}
