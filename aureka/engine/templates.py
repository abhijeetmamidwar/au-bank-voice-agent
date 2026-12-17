"""Every sentence the gate speaks. The model never writes an outcome, an OTP prompt or a refusal.

Three languages: English (en), Hindi (hi, also used for Hinglish) and Marathi (mr). The agent's voice is female,
so Hindi and Marathi verbs that refer to the agent use the feminine form. The Hindi and Marathi wording is a first
draft by the build: a native speaker of each language must read it before the demo (build plan, Day 2).
"""

from __future__ import annotations

from ..textutil import spoken_digits

AGENT_NAME = "Asha"  # a placeholder; change it here and the greeting follows

T: dict[str, dict[str, str]] = {
    "greeting": {
        "en": "Hello, this is {name}, an AI assistant for AU Small Finance Bank. This is a demonstration with simulated data. You can speak in English, Hindi or Marathi. How can I help you?",
        "hi": "नमस्ते, मैं {name} हूँ, AU स्मॉल फाइनेंस बैंक की AI सहायक। यह सिमुलेटेड डेटा के साथ एक डेमो है। आप हिंदी, अंग्रेज़ी या मराठी में बात कर सकते हैं। मैं आपकी क्या मदद करूँ?",
        "mr": "नमस्कार, मी {name}, AU स्मॉल फायनान्स बँकेची AI सहाय्यक. हा सिम्युलेटेड डेटासह डेमो आहे. तुम्ही मराठी, हिंदी किंवा इंग्रजीत बोलू शकता. मी तुम्हाला काय मदत करू?",
    },
    "otp_sent": {
        "en": "I've sent a 6-digit code by SMS to your registered mobile number, {purpose}. Please say the code, or key it in on the keypad.",
        "hi": "मैंने आपके रजिस्टर्ड मोबाइल नंबर पर SMS से 6 अंकों का कोड भेजा है, {purpose}। कृपया कोड बोलिए, या कीपैड पर डालिए।",
        "mr": "मी तुमच्या नोंदणीकृत मोबाइल नंबरवर SMS ने 6 अंकी कोड पाठवला आहे, {purpose}. कृपया कोड सांगा, किंवा कीपॅडवर टाका.",
    },
    "otp_resent": {
        "en": "That code has expired, so I've sent a new one. Please say it, or key it in.",
        "hi": "वह कोड एक्सपायर हो गया है, इसलिए मैंने नया कोड भेजा है। कृपया उसे बोलिए, या कीपैड पर डालिए।",
        "mr": "तो कोड कालबाह्य झाला आहे, म्हणून मी नवीन कोड पाठवला आहे. कृपया तो सांगा, किंवा कीपॅडवर टाका.",
    },
    "otp_reprompt": {
        "en": "I'm waiting for the 6-digit code from your SMS. Please say it digit by digit, or key it in on the keypad.",
        "hi": "मैं आपके SMS वाले 6 अंकों के कोड का इंतज़ार कर रही हूँ। कृपया एक-एक अंक बोलिए, या कीपैड पर डालिए।",
        "mr": "मी तुमच्या SMS मधील 6 अंकी कोडची वाट पाहत आहे. कृपया एक-एक अंक सांगा, किंवा कीपॅडवर टाका.",
    },
    "otp_partial": {
        "en": "I have {n} digits so far. Please continue.",
        "hi": "अभी तक मेरे पास {n} अंक हैं। कृपया आगे बोलिए।",
        "mr": "आतापर्यंत माझ्याकडे {n} अंक आहेत. कृपया पुढे सांगा.",
    },
    "otp_wrong": {
        "en": "That code didn't match. You have {left} tries left. Please say it again.",
        "hi": "यह कोड मेल नहीं खाया। आपके पास {left} कोशिशें बाकी हैं। कृपया दोबारा बोलिए।",
        "mr": "हा कोड जुळला नाही. तुमच्याकडे {left} प्रयत्न बाकी आहेत. कृपया पुन्हा सांगा.",
    },
    "otp_ok": {
        "en": "Thank you, you're verified.",
        "hi": "धन्यवाद, आपकी पहचान हो गई है।",
        "mr": "धन्यवाद, तुमची ओळख पटली आहे.",
    },
    "otp_locked": {
        "en": "That's too many wrong tries, so for your safety I'm connecting you to a colleague.",
        "hi": "कोड कई बार गलत हो गया है, इसलिए आपकी सुरक्षा के लिए मैं आपको हमारे सहकर्मी से जोड़ रही हूँ।",
        "mr": "कोड खूप वेळा चुकला आहे, म्हणून तुमच्या सुरक्षिततेसाठी मी तुम्हाला आमच्या सहकाऱ्याशी जोडत आहे.",
    },
    "otp_limit": {
        "en": "I can't send another code right now, so I'm connecting you to a colleague who can help.",
        "hi": "मैं अभी दूसरा कोड नहीं भेज सकती, इसलिए आपको सहकर्मी से जोड़ रही हूँ जो आपकी मदद कर सकते हैं।",
        "mr": "मी आत्ता दुसरा कोड पाठवू शकत नाही, म्हणून तुम्हाला मदत करू शकणाऱ्या सहकाऱ्याशी जोडत आहे.",
    },
    "otp_cancelled": {
        "en": "Okay, I've stopped the verification. Is there anything else I can help with?",
        "hi": "ठीक है, मैंने पहचान की प्रक्रिया रोक दी है। क्या मैं और कुछ मदद कर सकती हूँ?",
        "mr": "ठीक आहे, मी ओळख पडताळणी थांबवली आहे. आणखी काही मदत करू का?",
    },
    "choose_account": {
        "en": "Which account do you mean: {choices}?",
        "hi": "आप कौन सा खाता कह रहे हैं: {choices}?",
        "mr": "तुम्हाला कोणते खाते म्हणायचे आहे: {choices}?",
    },
    "choose_card": {
        "en": "Which card do you mean: {choices}?",
        "hi": "आप कौन सा कार्ड कह रहे हैं: {choices}?",
        "mr": "तुम्हाला कोणते कार्ड म्हणायचे आहे: {choices}?",
    },
    "choose_debit_card": {
        "en": "Which debit card do you mean: {choices}?",
        "hi": "आप कौन सा डेबिट कार्ड कह रहे हैं: {choices}?",
        "mr": "तुम्हाला कोणते डेबिट कार्ड म्हणायचे आहे: {choices}?",
    },
    "choice_account": {
        "en": "account {n}, {type} ending {digits}",
        "hi": "खाता {n}, {type}, अंत में {digits}",
        "mr": "खाते {n}, {type}, शेवटचे अंक {digits}",
    },
    "choice_card": {
        "en": "card {n}, your {kind} card ending {digits}",
        "hi": "कार्ड {n}, आपका {kind} कार्ड, अंत में {digits}",
        "mr": "कार्ड {n}, तुमचे {kind} कार्ड, शेवटचे अंक {digits}",
    },
    "or": {"en": "or", "hi": "या", "mr": "किंवा"},
    "choose_mode": {
        "en": "Do you want a temporary block, which the bank can lift later, or a permanent block, which cannot be undone?",
        "hi": "क्या आप अस्थायी ब्लॉक चाहेंगे, जिसे बैंक बाद में हटा सकता है, या स्थायी ब्लॉक, जिसे वापस नहीं किया जा सकता?",
        "mr": "तुम्हाला तात्पुरता ब्लॉक हवा आहे, जो बँक नंतर काढू शकते, की कायमचा ब्लॉक, जो परत घेता येत नाही?",
    },
    "readback_block_temp": {
        "en": "To confirm: you want to temporarily block your {kind} card ending {digits}. Say yes to go ahead, or no to cancel.",
        "hi": "पुष्टि के लिए: आप अपने {kind} कार्ड, अंत में {digits}, को अस्थायी रूप से ब्लॉक करना चाहते हैं। आगे बढ़ने के लिए हाँ कहिए, या रद्द करने के लिए नहीं।",
        "mr": "खात्रीसाठी: तुम्हाला तुमचे {kind} कार्ड, शेवटचे अंक {digits}, तात्पुरते ब्लॉक करायचे आहे. पुढे जाण्यासाठी होय म्हणा, किंवा रद्द करण्यासाठी नाही.",
    },
    "readback_block_perm": {
        "en": "To confirm: you want to permanently block your {kind} card ending {digits}. A permanent block cannot be undone. Say yes to go ahead, or no to cancel.",
        "hi": "पुष्टि के लिए: आप अपने {kind} कार्ड, अंत में {digits}, को स्थायी रूप से ब्लॉक करना चाहते हैं। स्थायी ब्लॉक वापस नहीं किया जा सकता। आगे बढ़ने के लिए हाँ कहिए, या रद्द करने के लिए नहीं।",
        "mr": "खात्रीसाठी: तुम्हाला तुमचे {kind} कार्ड, शेवटचे अंक {digits}, कायमचे ब्लॉक करायचे आहे. कायमचा ब्लॉक परत घेता येत नाही. पुढे जाण्यासाठी होय म्हणा, किंवा रद्द करण्यासाठी नाही.",
    },
    "readback_control": {
        "en": "To confirm: you want to turn {channel} use {state} on your debit card ending {digits}. Say yes to go ahead, or no to cancel.",
        "hi": "पुष्टि के लिए: आप अपने डेबिट कार्ड, अंत में {digits}, पर {channel} उपयोग {state} करना चाहते हैं। आगे बढ़ने के लिए हाँ कहिए, या रद्द करने के लिए नहीं।",
        "mr": "खात्रीसाठी: तुम्हाला तुमच्या डेबिट कार्डवर, शेवटचे अंक {digits}, {channel} वापर {state} करायचा आहे. पुढे जाण्यासाठी होय म्हणा, किंवा रद्द करण्यासाठी नाही.",
    },
    "confirm_unclear": {
        "en": "Sorry, I need a clear yes or no. Do you want me to go ahead?",
        "hi": "माफ़ कीजिए, मुझे साफ़ हाँ या नहीं चाहिए। क्या मैं आगे बढ़ूँ?",
        "mr": "माफ करा, मला स्पष्ट होय किंवा नाही हवे आहे. मी पुढे जाऊ का?",
    },
    "confirm_press1": {
        "en": "You can also press 1 on the keypad to go ahead, or 2 to cancel.",
        "hi": "आप कीपैड पर 1 दबाकर आगे बढ़ सकते हैं, या 2 दबाकर रद्द कर सकते हैं।",
        "mr": "तुम्ही कीपॅडवर 1 दाबून पुढे जाऊ शकता, किंवा 2 दाबून रद्द करू शकता.",
    },
    "confirm_cancelled": {
        "en": "Okay, I won't do that. Is there anything else I can help with?",
        "hi": "ठीक है, मैं वह नहीं करूँगी। क्या मैं और कुछ मदद कर सकती हूँ?",
        "mr": "ठीक आहे, मी ते करणार नाही. आणखी काही मदत करू का?",
    },
    "confirm_expired": {
        "en": "I didn't hear a confirmation, so I haven't changed anything. Is there anything else I can help with?",
        "hi": "मुझे पुष्टि नहीं सुनाई दी, इसलिए मैंने कुछ नहीं बदला है। क्या मैं और कुछ मदद कर सकती हूँ?",
        "mr": "मला खात्री ऐकू आली नाही, म्हणून मी काहीही बदललेले नाही. आणखी काही मदत करू का?",
    },
    "done_block_temp": {
        "en": "Done. Your {kind} card ending {digits} is now temporarily blocked. Your reference is {ref}, and I've sent it by SMS. To lift the block, please contact the bank.",
        "hi": "हो गया। आपका {kind} कार्ड, अंत में {digits}, अब अस्थायी रूप से ब्लॉक है। आपका रेफरेंस {ref} है, और मैंने इसे SMS से भेज दिया है। ब्लॉक हटाने के लिए कृपया बैंक से संपर्क करें।",
        "mr": "झाले. तुमचे {kind} कार्ड, शेवटचे अंक {digits}, आता तात्पुरते ब्लॉक आहे. तुमचा संदर्भ क्रमांक {ref} आहे, आणि तो मी SMS ने पाठवला आहे. ब्लॉक काढण्यासाठी कृपया बँकेशी संपर्क करा.",
    },
    "done_block_perm": {
        "en": "Done. Your {kind} card ending {digits} is now permanently blocked. Your reference is {ref}, and I've sent it by SMS.",
        "hi": "हो गया। आपका {kind} कार्ड, अंत में {digits}, अब स्थायी रूप से ब्लॉक है। आपका रेफरेंस {ref} है, और मैंने इसे SMS से भेज दिया है।",
        "mr": "झाले. तुमचे {kind} कार्ड, शेवटचे अंक {digits}, आता कायमचे ब्लॉक आहे. तुमचा संदर्भ क्रमांक {ref} आहे, आणि तो मी SMS ने पाठवला आहे.",
    },
    "done_control": {
        "en": "Done. {channel} use is now {state} on your debit card ending {digits}. Your reference is {ref}.",
        "hi": "हो गया। आपके डेबिट कार्ड, अंत में {digits}, पर {channel} उपयोग अब {state} है। आपका रेफरेंस {ref} है।",
        "mr": "झाले. तुमच्या डेबिट कार्डवर, शेवटचे अंक {digits}, {channel} वापर आता {state} आहे. तुमचा संदर्भ क्रमांक {ref} आहे.",
    },
    "bank_unknown": {
        "en": "I couldn't confirm that with the bank, so I can't tell you whether it went through. I'm connecting you to a colleague who can check right now.",
        "hi": "मैं बैंक से इसकी पुष्टि नहीं कर पाई, इसलिए मैं नहीं बता सकती कि यह हुआ या नहीं। मैं आपको अभी जाँच कर सकने वाले सहकर्मी से जोड़ रही हूँ।",
        "mr": "मी बँकेकडून याची खात्री करू शकले नाही, म्हणून ते झाले की नाही हे मी सांगू शकत नाही. मी तुम्हाला आत्ता तपासू शकणाऱ्या सहकाऱ्याशी जोडत आहे.",
    },
    "bank_down_read": {
        "en": "I can't reach the bank's system right now. I'm connecting you to a colleague.",
        "hi": "मैं अभी बैंक के सिस्टम तक नहीं पहुँच पा रही हूँ। मैं आपको सहकर्मी से जोड़ रही हूँ।",
        "mr": "मी आत्ता बँकेच्या सिस्टमपर्यंत पोहोचू शकत नाही. मी तुम्हाला सहकाऱ्याशी जोडत आहे.",
    },
    "already_blocked": {
        "en": "That card is already blocked, so there's nothing more for me to change.",
        "hi": "वह कार्ड पहले से ब्लॉक है, इसलिए मुझे कुछ और बदलने की ज़रूरत नहीं है।",
        "mr": "ते कार्ड आधीच ब्लॉक आहे, त्यामुळे मला आणखी काही बदलण्याची गरज नाही.",
    },
    "card_not_active": {
        "en": "That card isn't active, so I can't change its settings. A colleague can help with that.",
        "hi": "वह कार्ड सक्रिय नहीं है, इसलिए मैं उसकी सेटिंग नहीं बदल सकती। सहकर्मी इसमें मदद कर सकते हैं।",
        "mr": "ते कार्ड सक्रिय नाही, म्हणून मी त्याची सेटिंग बदलू शकत नाही. सहकारी यात मदत करू शकतात.",
    },
    "refuse_fraud": {
        "en": "For your safety I can't make changes on this call. I'm connecting you to our fraud team now.",
        "hi": "आपकी सुरक्षा के लिए मैं इस कॉल पर कोई बदलाव नहीं कर सकती। मैं आपको अभी हमारी फ्रॉड टीम से जोड़ रही हूँ।",
        "mr": "तुमच्या सुरक्षिततेसाठी मी या कॉलवर कोणतेही बदल करू शकत नाही. मी तुम्हाला आत्ता आमच्या फसवणूक विभागाशी जोडत आहे.",
    },
    "refuse_enable_24h": {
        "en": "For your safety I can't turn a card channel back on within 24 hours of a block or a fraud warning. A colleague can help with that. Would you like me to connect you?",
        "hi": "आपकी सुरक्षा के लिए मैं ब्लॉक या फ्रॉड चेतावनी के 24 घंटे के अंदर कार्ड का कोई चैनल दोबारा चालू नहीं कर सकती। सहकर्मी इसमें मदद कर सकते हैं। क्या मैं आपको जोड़ दूँ?",
        "mr": "तुमच्या सुरक्षिततेसाठी मी ब्लॉक किंवा फसवणूक इशाऱ्यानंतर 24 तासांच्या आत कार्डचा कोणताही चॅनल पुन्हा सुरू करू शकत नाही. सहकारी यात मदत करू शकतात. मी तुम्हाला जोडू का?",
    },
    "refuse_credit_control": {
        "en": "I can only change online, shop and ATM use on a debit card. For a credit card I can block it, or connect you to our cards team.",
        "hi": "मैं सिर्फ़ डेबिट कार्ड पर ऑनलाइन, दुकान और ATM उपयोग बदल सकती हूँ। क्रेडिट कार्ड को मैं ब्लॉक कर सकती हूँ, या कार्ड टीम से जोड़ सकती हूँ।",
        "mr": "मी फक्त डेबिट कार्डवर ऑनलाइन, दुकान आणि ATM वापर बदलू शकते. क्रेडिट कार्ड मी ब्लॉक करू शकते, किंवा कार्ड विभागाशी जोडू शकते.",
    },
    "invalid_choice": {
        "en": "I couldn't match that. Let me read the choices again.",
        "hi": "मैं इसे मिला नहीं पाई। मैं विकल्प दोबारा पढ़ती हूँ।",
        "mr": "मला ते जुळवता आले नाही. मी पर्याय पुन्हा वाचते.",
    },
    "handover": {
        "en": "I'm connecting you to our {team} team. They'll see what you've asked so far and how you were verified, and they'll check anything sensitive again themselves.",
        "hi": "मैं आपको हमारी {team} टीम से जोड़ रही हूँ। उन्हें दिखेगा कि आपने अब तक क्या पूछा और आपकी पहचान कैसे हुई, और संवेदनशील बातें वे खुद दोबारा जाँचेंगे।",
        "mr": "मी तुम्हाला आमच्या {team} विभागाशी जोडत आहे. तुम्ही आतापर्यंत काय विचारले आणि तुमची ओळख कशी पटली हे त्यांना दिसेल, आणि संवेदनशील बाबी ते स्वतः पुन्हा तपासतील.",
    },
    "team_cards": {"en": "cards", "hi": "कार्ड", "mr": "कार्ड"},
    "team_accounts": {"en": "accounts", "hi": "खाता", "mr": "खाते"},
    "team_deposits": {"en": "deposits", "hi": "जमा", "mr": "ठेव"},
    "team_loans": {"en": "loans", "hi": "लोन", "mr": "कर्ज"},
    "team_investments_insurance": {"en": "investments and insurance", "hi": "निवेश और बीमा", "mr": "गुंतवणूक आणि विमा"},
    "team_complaints": {"en": "complaints", "hi": "शिकायत", "mr": "तक्रार"},
    "team_fraud": {"en": "fraud", "hi": "फ्रॉड", "mr": "फसवणूक"},
    "profile_note": {
        "en": "Please note that the exact terms can depend on your profile, and a colleague can confirm what applies to you.",
        "hi": "कृपया ध्यान दें कि सटीक शर्तें आपकी प्रोफ़ाइल पर निर्भर कर सकती हैं, और सहकर्मी बता सकते हैं कि आप पर क्या लागू होता है।",
        "mr": "कृपया लक्षात घ्या की नेमक्या अटी तुमच्या प्रोफाइलवर अवलंबून असू शकतात, आणि तुम्हाला काय लागू होते ते सहकारी सांगू शकतात.",
    },
    "guard_replacement": {
        "en": "Sorry, I can't say that. Would you like me to connect you to a colleague, or can I help with something else?",
        "hi": "माफ़ कीजिए, मैं यह नहीं कह सकती। क्या आप चाहेंगे कि मैं आपको सहकर्मी से जोड़ दूँ, या मैं कुछ और मदद करूँ?",
        "mr": "माफ करा, मी हे सांगू शकत नाही. तुम्हाला सहकाऱ्याशी जोडू का, किंवा मी आणखी काही मदत करू?",
    },
    "fraud_warning": {
        "en": "Please stop. Don't share any code, PIN or password with anyone, even if they say they're from the bank. The bank never asks for these. I'm connecting you to our fraud team right now.",
        "hi": "कृपया रुकिए। किसी के भी साथ कोई कोड, पिन या पासवर्ड साझा न करें, चाहे वे खुद को बैंक का बताएँ। बैंक कभी ये नहीं माँगता। मैं आपको अभी हमारी फ्रॉड टीम से जोड़ रही हूँ।",
        "mr": "कृपया थांबा. कोणालाही कोणताही कोड, पिन किंवा पासवर्ड सांगू नका, ते स्वतःला बँकेचे म्हणत असले तरी. बँक कधीही हे मागत नाही. मी तुम्हाला आत्ता आमच्या फसवणूक विभागाशी जोडत आहे.",
    },
    "closing_quiet": {
        "en": "I haven't heard from you, so I'll end the call now. You can call back any time. Goodbye.",
        "hi": "मुझे आपकी आवाज़ नहीं सुनाई दी, इसलिए मैं कॉल समाप्त कर रही हूँ। आप कभी भी दोबारा कॉल कर सकते हैं। अलविदा।",
        "mr": "मला तुमचा आवाज ऐकू आला नाही, म्हणून मी कॉल संपवत आहे. तुम्ही कधीही पुन्हा कॉल करू शकता. नमस्कार.",
    },
    "closing_end": {
        "en": "Thank you for calling AU Bank. Goodbye.",
        "hi": "AU बैंक को कॉल करने के लिए धन्यवाद। अलविदा।",
        "mr": "AU बँकेला कॉल केल्याबद्दल धन्यवाद. नमस्कार.",
    },
    "model_down": {
        "en": "I'm having trouble on my side right now. I'm connecting you to a colleague who can help.",
        "hi": "मुझे अभी अपनी तरफ़ से कुछ दिक्कत आ रही है। मैं आपको मदद कर सकने वाले सहकर्मी से जोड़ रही हूँ।",
        "mr": "मला आत्ता माझ्या बाजूने काही अडचण येत आहे. मी तुम्हाला मदत करू शकणाऱ्या सहकाऱ्याशी जोडत आहे.",
    },
    "holding": {
        "en": "One moment, I'm checking with the bank.",
        "hi": "एक पल, मैं बैंक से जाँच रही हूँ।",
        "mr": "एक क्षण, मी बँकेकडे तपासत आहे.",
    },
    "low_conf_retry": {
        "en": "Sorry, I didn't catch that. Could you say it again?",
        "hi": "माफ़ कीजिए, मैं सुन नहीं पाई। क्या आप दोबारा बोल सकते हैं?",
        "mr": "माफ करा, मला ऐकू आले नाही. तुम्ही पुन्हा सांगू शकाल का?",
    },
    "low_conf_offer": {
        "en": "I'm still having trouble hearing you. I'll connect you to a colleague.",
        "hi": "मुझे अब भी आपकी बात सुनने में दिक्कत हो रही है। मैं आपको सहकर्मी से जोड़ रही हूँ।",
        "mr": "मला अजूनही तुमचे बोलणे ऐकण्यात अडचण येत आहे. मी तुम्हाला सहकाऱ्याशी जोडत आहे.",
    },
    "call_limit": {
        "en": "We've reached the time limit for this call, so I'm connecting you to a colleague.",
        "hi": "इस कॉल की समय-सीमा पूरी हो गई है, इसलिए मैं आपको सहकर्मी से जोड़ रही हूँ।",
        "mr": "या कॉलची वेळमर्यादा संपली आहे, म्हणून मी तुम्हाला सहकाऱ्याशी जोडत आहे.",
    },
    "repeat_request": {
        "en": "I can see I'm not getting this right for you. Let me connect you to a colleague.",
        "hi": "मुझे लग रहा है कि मैं आपकी बात ठीक से पूरी नहीं कर पा रही। मैं आपको सहकर्मी से जोड़ती हूँ।",
        "mr": "मला जाणवते की मी तुमचे काम नीट करू शकत नाही. मी तुम्हाला सहकाऱ्याशी जोडते.",
    },
}

CHANNEL = {
    "online": {"en": "online", "hi": "ऑनलाइन", "mr": "ऑनलाइन"},
    "shop": {"en": "shop (POS)", "hi": "दुकान (POS)", "mr": "दुकान (POS)"},
    "atm": {"en": "ATM", "hi": "ATM", "mr": "ATM"},
}
STATE = {"on": {"en": "on", "hi": "चालू", "mr": "सुरू"}, "off": {"en": "off", "hi": "बंद", "mr": "बंद"}}
KIND = {"debit": {"en": "debit", "hi": "डेबिट", "mr": "डेबिट"}, "credit": {"en": "credit", "hi": "क्रेडिट", "mr": "क्रेडिट"}}
PURPOSE = {
    "read": {"en": "to view your account details", "hi": "खाते की जानकारी देखने के लिए", "mr": "खात्याची माहिती पाहण्यासाठी"},
    "act": {"en": "to change a card on your account", "hi": "कार्ड में बदलाव करने के लिए", "mr": "कार्डमध्ये बदल करण्यासाठी"},
}
ACCOUNT_TYPE = {
    "Savings Account": {"en": "savings", "hi": "बचत", "mr": "बचत"},
    "Current Account": {"en": "current", "hi": "चालू", "mr": "चालू"},
}
TEAMS = ("cards", "accounts", "deposits", "loans", "investments_insurance", "complaints", "fraud")


def norm_lang(lang: str | None) -> str:
    return lang if lang in ("en", "hi", "mr") else "en"


def render(key: str, lang: str, **params) -> str:
    lang = norm_lang(lang)
    entry = T[key]
    text = entry.get(lang) or entry["en"]
    params.setdefault("name", AGENT_NAME)
    return text.format(**params) if params else text


def team_name(team: str, lang: str) -> str:
    return render(f"team_{team}", lang)


def join_choices(items: list[str], lang: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f", {render('or', lang)} " + items[-1]


def digits(last4: str) -> str:
    return spoken_digits(last4)
