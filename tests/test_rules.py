from queuesense.rules import assess, clean_vitals

def test_zero_bp_and_invalid_spo2_are_missing():
    v=clean_vitals({'bp_systolic':'0','bp_diastolic':'0','spo2_pct':'999'})
    assert v['bp_systolic'] is None and v['spo2_pct'] is None

def test_critical_oxygen_escalates():
    assert assess({'age_years':'40','spo2_pct':'84','chief_complaint':'cough'})['level']==1

def test_chest_pain_red_flag():
    p=assess({'age_years':'58','chief_complaint':'chest pain and sweating'})
    assert p['level']==2 and 'RF_CHEST_PAIN_CARDIAC' in p['flags']

def test_insufficient_intake_abstains():
    assert assess({'age_years':'35','chief_complaint':'-','pulse_bpm':'90'})['abstain']
