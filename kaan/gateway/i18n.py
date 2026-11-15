"""Plain-language alerts and fix cards in English, Hindi and Tamil.

Every alert says what is happening, what it costs in rupees, and one action.
The Hindi and Tamil strings were written for the prototype and should be read
by a native-speaking technician before the pilot.
"""
from __future__ import annotations

LANGS = ("en", "hi", "ta")

T: dict[str, dict[str, dict[str, str]]] = {
    "break_idle": {
        "en": {"title": "{name} is running with nothing to do",
               "body": "The line is on break but {name} is still drawing {kw} kW. Left on until {until}, that is ₹{cost}.",
               "action": "Switch it off now. Start it again with the line."},
        "hi": {"title": "{name} बिना काम के चल रहा है",
               "body": "लाइन ब्रेक पर है, फिर भी {name} {kw} kW खींच रहा है। {until} बजे तक चालू रहा तो ₹{cost} बेकार जाएंगे।",
               "action": "अभी बंद करें। लाइन चालू होने पर फिर चला लें।"},
        "ta": {"title": "{name} வேலையின்றி ஓடுகிறது",
               "body": "லைன் இடைவேளையில் உள்ளது; ஆனால் {name} இன்னும் {kw} kW எடுக்கிறது. {until} வரை ஓடினால் ₹{cost} வீணாகும்.",
               "action": "இப்போதே நிறுத்துங்கள். லைன் தொடங்கும்போது மீண்டும் இயக்கலாம்."},
    },
    "after_shift": {
        "en": {"title": "{name} is still on after the shift",
               "body": "The shift has ended and {name} is drawing {kw} kW with no work. It usually runs on for about {median} minutes — ₹{cost}.",
               "action": "Switch it off before you leave."},
        "hi": {"title": "शिफ्ट के बाद भी {name} चालू है",
               "body": "शिफ्ट खत्म हो गई है और {name} बिना काम के {kw} kW खींच रहा है। आम तौर पर यह करीब {median} मिनट और चलता है — ₹{cost}।",
               "action": "जाने से पहले बंद करें।"},
        "ta": {"title": "ஷிஃப்ட் முடிந்தும் {name} ஓடுகிறது",
               "body": "ஷிஃப்ட் முடிந்துவிட்டது; {name} வேலையின்றி {kw} kW எடுக்கிறது. வழக்கமாக இது இன்னும் சுமார் {median} நிமிடம் ஓடும் — ₹{cost}.",
               "action": "கிளம்பும் முன் நிறுத்துங்கள்."},
    },
    "overnight": {
        "en": {"title": "{name} is on with the plant shut",
               "body": "Nobody is producing, but {name} is drawing {kw} kW. Left on until {until}, that is ₹{cost}.{leak}",
               "leak": " With no air being used, it is only feeding leaks.",
               "action": "Switch it off now."},
        "hi": {"title": "प्लांट बंद है, पर {name} चालू है",
               "body": "उत्पादन बंद है, फिर भी {name} {kw} kW खींच रहा है। {until} बजे तक चालू रहा तो ₹{cost} बेकार जाएंगे।{leak}",
               "leak": " हवा कोई इस्तेमाल नहीं कर रहा — यह सिर्फ लीकेज भर रहा है।",
               "action": "अभी बंद करें।"},
        "ta": {"title": "ஆலை மூடியிருக்கிறது; {name} ஓடுகிறது",
               "body": "உற்பத்தி இல்லை; ஆனால் {name} {kw} kW எடுக்கிறது. {until} வரை ஓடினால் ₹{cost} வீணாகும்.{leak}",
               "leak": " காற்றை யாரும் பயன்படுத்தவில்லை — இது கசிவுகளுக்கு மட்டுமே காற்று ஊட்டுகிறது.",
               "action": "இப்போதே நிறுத்துங்கள்."},
    },
    "leak": {
        "en": {"title": "Air is leaking in every break",
               "body": "With the line stopped, the compressor still draws {leak_kw} kW more than it would with tight pipes — about {pct}% of its capacity is feeding leaks, ≈ ₹{cost_week} a week. Power data shows how much leaks, not where.",
               "action": "Book an ultrasonic leak walk."},
        "hi": {"title": "हर ब्रेक में हवा लीक हो रही है",
               "body": "लाइन रुकने पर भी कंप्रेसर {leak_kw} kW ज़्यादा खींचता है — उसकी क्षमता का करीब {pct}% लीकेज में जा रहा है, यानी हफ्ते में ≈ ₹{cost_week}। बिजली के आंकड़े बताते हैं कितना लीक है, कहाँ है यह नहीं।",
               "action": "अल्ट्रासोनिक लीक जांच करवाएं।"},
        "ta": {"title": "ஒவ்வொரு இடைவேளையிலும் காற்று கசிகிறது",
               "body": "லைன் நின்றிருக்கும்போதும் கம்ப்ரசர் {leak_kw} kW கூடுதலாக எடுக்கிறது — அதன் திறனில் சுமார் {pct}% கசிவில் போகிறது; வாரத்திற்கு ≈ ₹{cost_week}. மின் தரவு எவ்வளவு கசிகிறது என்று சொல்லும்; எங்கே என்று சொல்லாது.",
               "action": "அல்ட்ராசோனிக் கசிவு ஆய்வுக்கு ஏற்பாடு செய்யுங்கள்."},
    },
    "peak_shift": {
        "en": {"title": "{name} runs in the costly evening peak",
               "body": "It uses {kwh_day} kWh a day between 18:00 and 22:00, when each unit costs ₹{adder} more. Running it at 11:00 does the same job for ≈ ₹{save_month} less a month.",
               "action": "Run it at 11:00, not 19:00."},
        "hi": {"title": "{name} महंगे शाम के पीक समय में चलता है",
               "body": "यह रोज़ 18:00 से 22:00 के बीच {kwh_day} kWh खर्च करता है, जब हर यूनिट ₹{adder} महंगी होती है। 11:00 बजे चलाने पर वही काम महीने में ≈ ₹{save_month} सस्ता होगा।",
               "action": "इसे 19:00 की जगह 11:00 बजे चलाएं।"},
        "ta": {"title": "{name} விலை அதிகமான மாலை பீக் நேரத்தில் ஓடுகிறது",
               "body": "இது தினமும் 18:00–22:00 இடையே {kwh_day} kWh பயன்படுத்துகிறது; அப்போது ஒரு யூனிட்டுக்கு ₹{adder} கூடுதல். 11:00 மணிக்கு ஓட்டினால் அதே வேலை மாதம் ≈ ₹{save_month} குறைவாக முடியும்.",
               "action": "19:00-க்கு பதிலாக 11:00 மணிக்கு ஓட்டுங்கள்."},
    },
    "misalignment": {
        "en": {"title": "{name}: high vibration — check alignment",
               "body": "Vibration is {vel} mm/s (zone {zone}, {std}; acceptable up to {limit}). Most of it is at twice running speed — the signature of a misaligned coupling. It also makes the motor draw more power.",
               "action": "Check coupling alignment and soft foot at the next shutdown."},
        "hi": {"title": "{name}: कंपन ज़्यादा — अलाइनमेंट जांचें",
               "body": "कंपन {vel} mm/s है (ज़ोन {zone}, {std}; {limit} तक ठीक)। ज़्यादातर कंपन घूमने की गति के दुगुने पर है — यह कपलिंग मिसअलाइनमेंट का संकेत है। इससे मोटर बिजली भी ज़्यादा खींचती है।",
               "action": "अगले शटडाउन में कपलिंग अलाइनमेंट और सॉफ्ट फुट जांचें।"},
        "ta": {"title": "{name}: அதிர்வு அதிகம் — அலைன்மென்ட் சரிபார்க்கவும்",
               "body": "அதிர்வு {vel} mm/s (மண்டலம் {zone}, {std}; {limit} வரை ஏற்கத்தக்கது). பெரும்பகுதி சுழற்சி வேகத்தின் இரு மடங்கில் உள்ளது — இது கப்ளிங் மிஸ்அலைன்மென்ட்டின் அறிகுறி. இதனால் மோட்டார் கூடுதல் மின்சாரமும் எடுக்கிறது.",
               "action": "அடுத்த ஷட்டவுனில் கப்ளிங் அலைன்மென்ட், சாஃப்ட் ஃபுட் சரிபார்க்கவும்."},
    },
    "unbalance": {
        "en": {"title": "{name}: high vibration — check balance",
               "body": "Vibration is {vel} mm/s (zone {zone}, {std}; acceptable up to {limit}). Most of it is at running speed — the signature of unbalance, often dirt built up on the impeller.",
               "action": "Clean and balance the rotor at the next shutdown."},
        "hi": {"title": "{name}: कंपन ज़्यादा — बैलेंस जांचें",
               "body": "कंपन {vel} mm/s है (ज़ोन {zone}, {std}; {limit} तक ठीक)। ज़्यादातर कंपन घूमने की गति पर है — यह असंतुलन का संकेत है, अक्सर इम्पेलर पर जमी गंदगी से।",
               "action": "अगले शटडाउन में रोटर साफ करके बैलेंस करें।"},
        "ta": {"title": "{name}: அதிர்வு அதிகம் — பேலன்ஸ் சரிபார்க்கவும்",
               "body": "அதிர்வு {vel} mm/s (மண்டலம் {zone}, {std}; {limit} வரை ஏற்கத்தக்கது). பெரும்பகுதி சுழற்சி வேகத்தில் உள்ளது — இது சமநிலையின்மையின் அறிகுறி; பெரும்பாலும் இம்பெல்லரில் படிந்த அழுக்கால்.",
               "action": "அடுத்த ஷட்டவுனில் ரோட்டரை சுத்தம் செய்து பேலன்ஸ் செய்யவும்."},
    },
    "vibration": {
        "en": {"title": "{name}: high vibration",
               "body": "Vibration is {vel} mm/s (zone {zone}, {std}; acceptable up to {limit}).",
               "action": "Inspect mounting bolts, coupling and bearings."},
        "hi": {"title": "{name}: कंपन ज़्यादा",
               "body": "कंपन {vel} mm/s है (ज़ोन {zone}, {std}; {limit} तक ठीक)।",
               "action": "फाउंडेशन बोल्ट, कपलिंग और बेयरिंग जांचें।"},
        "ta": {"title": "{name}: அதிர்வு அதிகம்",
               "body": "அதிர்வு {vel} mm/s (மண்டலம் {zone}, {std}; {limit} வரை ஏற்கத்தக்கது).",
               "action": "அடித்தள போல்ட், கப்ளிங், பேரிங் ஆகியவற்றை சரிபார்க்கவும்."},
    },
    "bearing": {
        "en": {"title": "{name}: early bearing wear ({part})",
               "body": "The sensor hears a repeating knock at the bearing's {part} frequency ({freq} Hz), {ratio}× above the background. Overall vibration is still {vel} mm/s (zone {zone}) — this is early, so there is time to plan.",
               "action": "Order bearing {bearing}. Re-grease, and replace it at the next planned shutdown."},
        "hi": {"title": "{name}: बेयरिंग घिसने की शुरुआत ({part})",
               "body": "सेंसर को बेयरिंग की {part} आवृत्ति ({freq} Hz) पर बार-बार खटखट सुनाई दे रही है, सामान्य से {ratio} गुना। कुल कंपन अभी {vel} mm/s (ज़ोन {zone}) है — यह शुरुआती चरण है, योजना बनाने का समय है।",
               "action": "बेयरिंग {bearing} मंगवाएं। ग्रीस करें और अगले शटडाउन में बदलें।"},
        "ta": {"title": "{name}: பேரிங் தேய்மானம் தொடங்கியுள்ளது ({part})",
               "body": "பேரிங்கின் {part} அதிர்வெண்ணில் ({freq} Hz) தொடர்ந்து தட்டும் சத்தம் சென்சாருக்கு கேட்கிறது; இயல்பை விட {ratio} மடங்கு. மொத்த அதிர்வு இன்னும் {vel} mm/s (மண்டலம் {zone}) — இது ஆரம்ப நிலை; திட்டமிட நேரம் உள்ளது.",
               "action": "பேரிங் {bearing} ஆர்டர் செய்யுங்கள். கிரீஸ் போட்டு, அடுத்த ஷட்டவுனில் மாற்றுங்கள்."},
    },
    "temperature": {
        "en": {"title": "{name} is running hot", "body": "The bearing housing is at {temp} °C.{normal}",
               "normal": " Its normal is about {n} °C.", "action": "Check cooling air, grease and load."},
        "hi": {"title": "{name} गर्म चल रहा है", "body": "बेयरिंग हाउसिंग {temp} °C पर है।{normal}",
               "normal": " इसका सामान्य तापमान करीब {n} °C है।", "action": "कूलिंग हवा, ग्रीस और लोड जांचें।"},
        "ta": {"title": "{name} சூடாக ஓடுகிறது", "body": "பேரிங் ஹவுசிங் {temp} °C-ல் உள்ளது.{normal}",
               "normal": " இதன் இயல்பு வெப்பநிலை சுமார் {n} °C.", "action": "குளிர்விக்கும் காற்று, கிரீஸ், லோடு ஆகியவற்றை சரிபார்க்கவும்."},
    },
    "anomaly": {
        "en": {"title": "{name} is not behaving like itself",
               "body": "{feature} is {times}× this motor's own normal (learned in its first two weeks). No standard limit is crossed yet.",
               "action": "Have a look on your next round."},
        "hi": {"title": "{name} का व्यवहार सामान्य से अलग है",
               "body": "{feature} इस मोटर के अपने सामान्य स्तर (पहले दो हफ्तों में सीखा गया) से {times} गुना है। अभी कोई मानक सीमा पार नहीं हुई।",
               "action": "अगले राउंड में देख लें।"},
        "ta": {"title": "{name} வழக்கத்திற்கு மாறாக இயங்குகிறது",
               "body": "{feature} இந்த மோட்டாரின் சொந்த இயல்பு நிலையை (முதல் இரண்டு வாரங்களில் கற்றது) விட {times} மடங்கு. இன்னும் எந்த தர வரம்பும் மீறப்படவில்லை.",
               "action": "அடுத்த சுற்றில் பார்த்துவிடுங்கள்."},
    },
    "drawing_more": {
        "en": {"title": "{name} is drawing more power for the same work",
               "body": "It is using {pct}% more than its own normal at this output — about {extra_kw} kW extra, ≈ ₹{cost_week} a week.",
               "action": "Check for a dragging bearing, tight belt, blocked filter or valve."},
        "hi": {"title": "{name} उसी काम के लिए ज़्यादा बिजली खींच रहा है",
               "body": "यह अपने सामान्य से {pct}% ज़्यादा बिजली ले रहा है — करीब {extra_kw} kW ज़्यादा, हफ्ते में ≈ ₹{cost_week}।",
               "action": "जाम बेयरिंग, कसी बेल्ट, बंद फिल्टर या वाल्व जांचें।"},
        "ta": {"title": "{name} அதே வேலைக்கு கூடுதல் மின்சாரம் எடுக்கிறது",
               "body": "இது தன் இயல்பை விட {pct}% கூடுதலாக எடுக்கிறது — சுமார் {extra_kw} kW கூடுதல்; வாரத்திற்கு ≈ ₹{cost_week}.",
               "action": "இறுகிய பேரிங், இறுக்கமான பெல்ட், அடைத்த ஃபில்டர் அல்லது வால்வை சரிபார்க்கவும்."},
    },
}

PARTS = {"outer race": {"hi": "बाहरी रेस", "ta": "வெளி ரேஸ்"}, "inner race": {"hi": "भीतरी रेस", "ta": "உள் ரேஸ்"},
         "rolling element": {"hi": "बॉल", "ta": "பால்"}}
FEATURES = {
    "vel_rms": {"en": "Vibration velocity", "hi": "कंपन वेग", "ta": "அதிர்வு வேகம்"},
    "hf_rms": {"en": "High-frequency vibration", "hi": "उच्च-आवृत्ति कंपन", "ta": "உயர்-அதிர்வெண் அதிர்வு"},
    "acc_rms": {"en": "Vibration level", "hi": "कंपन स्तर", "ta": "அதிர்வு அளவு"},
    "kurtosis": {"en": "Impulsiveness", "hi": "झटकेदार कंपन", "ta": "தட்டல் தன்மை"},
    "env_max": {"en": "Bearing-band energy", "hi": "बेयरिंग-बैंड ऊर्जा", "ta": "பேரிங்-பேண்ட் ஆற்றல்"},
    "temp_c": {"en": "Temperature", "hi": "तापमान", "ta": "வெப்பநிலை"},
}

# Fix cards: what the technician does, in order.
STEPS: dict[str, dict[str, list[str]]] = {
    "idle": {
        "en": ["Check nobody is working on the machine.", "Press STOP at its starter.", "Tap Done. KAAN confirms from the meter and credits the saving."],
        "hi": ["देख लें कि मशीन पर कोई काम नहीं कर रहा।", "स्टार्टर पर STOP दबाएं।", "Done दबाएं। KAAN मीटर से पुष्टि करके बचत दर्ज करेगा।"],
        "ta": ["இயந்திரத்தில் யாரும் வேலை செய்யவில்லை என உறுதி செய்யுங்கள்.", "ஸ்டார்ட்டரில் STOP அழுத்துங்கள்.", "Done தட்டுங்கள். KAAN மீட்டர் மூலம் உறுதிசெய்து சேமிப்பை பதிவு செய்யும்."],
    },
    "leak": {
        "en": ["In a break, walk the air lines with an ultrasonic detector (or soap solution).", "Tag every leak; fix couplings, hoses, drains and FRL units first.", "Tap Done. KAAN compares compressor power in breaks before and after."],
        "hi": ["ब्रेक में अल्ट्रासोनिक डिटेक्टर (या साबुन के घोल) से एयर लाइन जांचें।", "हर लीक पर टैग लगाएं; पहले कपलिंग, होज़, ड्रेन और FRL ठीक करें।", "Done दबाएं। KAAN ब्रेक में कंप्रेसर की बिजली पहले और बाद की तुलना करेगा।"],
        "ta": ["இடைவேளையில் அல்ட்ராசோனிக் டிடெக்டர் (அல்லது சோப்பு கரைசல்) கொண்டு காற்றுக் குழாய்களை சோதியுங்கள்.", "ஒவ்வொரு கசிவுக்கும் டேக் போடுங்கள்; முதலில் கப்ளிங், ஹோஸ், ட்ரெய்ன், FRL சரிசெய்யுங்கள்.", "Done தட்டுங்கள். KAAN இடைவேளையில் கம்ப்ரசர் மின்சாரத்தை முன்-பின் ஒப்பிடும்."],
    },
    "peak_shift": {
        "en": ["Move the pump's timer (or the operator's routine) to 11:00.", "Check the tank still fills before the evening.", "Tap Done. KAAN credits the rupees moved out of the peak."],
        "hi": ["पंप का टाइमर (या ऑपरेटर की दिनचर्या) 11:00 बजे पर करें।", "देखें कि टंकी शाम से पहले भर जाती है।", "Done दबाएं। KAAN पीक से हटाई गई राशि दर्ज करेगा।"],
        "ta": ["பம்பின் டைமரை (அல்லது ஆபரேட்டர் வழக்கத்தை) 11:00 மணிக்கு மாற்றுங்கள்.", "மாலைக்கு முன் தொட்டி நிரம்புகிறதா என பாருங்கள்.", "Done தட்டுங்கள். KAAN பீக் நேரத்திலிருந்து நகர்த்திய தொகையை பதிவு செய்யும்."],
    },
    "misalignment": {
        "en": ["Lock out the motor. Check coupling gap and offset with a dial gauge or straight edge.", "Check for soft foot: loosen each foot bolt in turn and watch the gauge.", "Shim, re-tighten, run, then tap Done. KAAN re-checks vibration and power."],
        "hi": ["मोटर लॉक-आउट करें। डायल गेज या स्ट्रेट एज से कपलिंग का गैप और ऑफसेट जांचें।", "सॉफ्ट फुट जांचें: हर फुट बोल्ट बारी-बारी ढीला करके गेज देखें।", "शिम लगाएं, कसें, चलाएं, फिर Done दबाएं। KAAN कंपन और बिजली दोबारा जांचेगा।"],
        "ta": ["மோட்டாரை லாக்-அவுட் செய்யுங்கள். டயல் கேஜ் அல்லது ஸ்ட்ரெய்ட் எட்ஜ் கொண்டு கப்ளிங் இடைவெளி, ஆஃப்செட் சோதியுங்கள்.", "சாஃப்ட் ஃபுட் சோதனை: ஒவ்வொரு ஃபுட் போல்ட்டையும் தளர்த்தி கேஜை கவனியுங்கள்.", "ஷிம் வைத்து, இறுக்கி, ஓட்டி, பின் Done தட்டுங்கள். KAAN அதிர்வையும் மின்சாரத்தையும் மீண்டும் சோதிக்கும்."],
    },
    "unbalance": {
        "en": ["Lock out the motor. Open the casing and clean the impeller evenly.", "Look for a missing balance weight or a damaged blade.", "Run, then tap Done. KAAN re-checks vibration."],
        "hi": ["मोटर लॉक-आउट करें। केसिंग खोलकर इम्पेलर बराबर साफ करें।", "देखें कोई बैलेंस वेट गायब या ब्लेड खराब तो नहीं।", "चलाएं, फिर Done दबाएं। KAAN कंपन दोबारा जांचेगा।"],
        "ta": ["மோட்டாரை லாக்-அவுட் செய்யுங்கள். கேசிங்கை திறந்து இம்பெல்லரை சீராக சுத்தம் செய்யுங்கள்.", "பேலன்ஸ் எடை காணாமல் போயுள்ளதா, பிளேடு சேதமா என பாருங்கள்.", "ஓட்டி, பின் Done தட்டுங்கள். KAAN அதிர்வை மீண்டும் சோதிக்கும்."],
    },
    "vibration": {
        "en": ["Check foundation and mounting bolts for looseness.", "Check the coupling and listen to both bearings.", "Fix what you find, then tap Done."],
        "hi": ["फाउंडेशन और माउंटिंग बोल्ट ढीले तो नहीं, जांचें।", "कपलिंग जांचें और दोनों बेयरिंग की आवाज़ सुनें।", "जो मिले उसे ठीक करें, फिर Done दबाएं।"],
        "ta": ["அடித்தள, மவுண்டிங் போல்ட்கள் தளர்வாக உள்ளதா என பாருங்கள்.", "கப்ளிங்கை சோதித்து, இரு பேரிங்குகளின் சத்தத்தையும் கேளுங்கள்.", "கண்டதை சரிசெய்து, பின் Done தட்டுங்கள்."],
    },
    "bearing": {
        "en": ["Order the bearing now; do not wait for noise or heat.", "Re-grease with the right grade and quantity; do not over-grease.", "Replace at the next planned shutdown, then tap Done."],
        "hi": ["बेयरिंग अभी मंगवाएं; आवाज़ या गर्मी का इंतज़ार न करें।", "सही ग्रेड और मात्रा की ग्रीस लगाएं; ज़्यादा ग्रीस न भरें।", "अगले नियोजित शटडाउन में बदलें, फिर Done दबाएं।"],
        "ta": ["பேரிங்கை இப்போதே ஆர்டர் செய்யுங்கள்; சத்தம் அல்லது சூடு வரும் வரை காத்திருக்க வேண்டாம்.", "சரியான தரம், அளவில் கிரீஸ் போடுங்கள்; அதிகமாக நிரப்ப வேண்டாம்.", "அடுத்த திட்டமிட்ட ஷட்டவுனில் மாற்றி, பின் Done தட்டுங்கள்."],
    },
    "temperature": {
        "en": ["Check the fan cover and cooling fins are not blocked.", "Check grease and that the load is not above nameplate current.", "Tap Done when it is back to normal."],
        "hi": ["फैन कवर और कूलिंग फिन बंद तो नहीं, जांचें।", "ग्रीस जांचें और देखें कि लोड नेमप्लेट करंट से ऊपर न हो।", "सामान्य होने पर Done दबाएं।"],
        "ta": ["ஃபேன் கவர், கூலிங் ஃபின்கள் அடைபடவில்லை என பாருங்கள்.", "கிரீஸை சோதித்து, லோடு நேம்ப்ளேட் கரண்ட்டை மீறவில்லை என பாருங்கள்.", "இயல்புக்கு திரும்பியதும் Done தட்டுங்கள்."],
    },
    "anomaly": {
        "en": ["Look, listen and feel at the motor on your next round.", "Compare with the motor next to it.", "Tap Done with what you found."],
        "hi": ["अगले राउंड में मोटर को देखें, सुनें और छूकर जांचें।", "पास वाली मोटर से तुलना करें।", "जो मिला वह दर्ज करके Done दबाएं।"],
        "ta": ["அடுத்த சுற்றில் மோட்டாரை பார்த்து, கேட்டு, தொட்டு சோதியுங்கள்.", "அருகிலுள்ள மோட்டாருடன் ஒப்பிடுங்கள்.", "கண்டதை குறித்து Done தட்டுங்கள்."],
    },
    "drawing_more": {
        "en": ["Check for mechanical drag: bearings, belt tension, alignment.", "Check for a blocked filter, a part-closed valve or a damper.", "Fix it, then tap Done. KAAN compares power before and after."],
        "hi": ["यांत्रिक रुकावट जांचें: बेयरिंग, बेल्ट का तनाव, अलाइनमेंट।", "बंद फिल्टर, आधा बंद वाल्व या डैम्पर जांचें।", "ठीक करें, फिर Done दबाएं। KAAN बिजली पहले और बाद की तुलना करेगा।"],
        "ta": ["இயந்திர உராய்வை சோதியுங்கள்: பேரிங், பெல்ட் இறுக்கம், அலைன்மென்ட்.", "அடைத்த ஃபில்டர், பாதி மூடிய வால்வு அல்லது டேம்பர் உள்ளதா என பாருங்கள்.", "சரிசெய்து, பின் Done தட்டுங்கள். KAAN மின்சாரத்தை முன்-பின் ஒப்பிடும்."],
    },
}


def hhmm(t: int) -> str:
    m = int(t) % 1440
    return f"{m // 60:02d}:{m % 60:02d}"


def rupees(v: float) -> str:
    """Indian digit grouping: 1,29,600."""
    n = int(round(v))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if n < 0 else "") + s


def render(alert: dict, name: str, lang: str = "en") -> dict:
    """Return {title, body, action, steps} for an alert in the chosen language."""
    lang = lang if lang in LANGS else "en"
    kind = alert["kind"]
    tpl = T.get(kind, {}).get(lang) or T[kind]["en"]
    p = dict(alert["params"])
    p["name"] = name
    if "until" in p and p["until"] is not None:
        p["until"] = hhmm(p["until"])
    for k in ("cost", "cost_week", "save_month"):
        if k in p and p[k] is not None:
            p[k] = rupees(p[k])
    if kind == "overnight":
        p["leak"] = tpl["leak"] if p.get("is_compressor") else ""
    if kind == "temperature":
        p["normal"] = tpl["normal"].format(n=p["normal"]) if p.get("normal") is not None else ""
    if kind == "bearing" and lang != "en":
        p["part"] = PARTS.get(p["part"], {}).get(lang, p["part"])
    if kind == "anomaly":
        p["feature"] = FEATURES.get(p.get("feature"), {}).get(lang, str(p.get("feature")))
    steps_key = "idle" if kind in ("break_idle", "after_shift", "overnight") else kind
    steps = STEPS.get(steps_key, {}).get(lang) or STEPS.get(steps_key, {}).get("en", [])
    return {"title": tpl["title"].format(**p), "body": tpl["body"].format(**p), "action": tpl["action"].format(**p),
            "steps": steps}
