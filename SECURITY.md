# Security and data handling

VoiceShield is a research baseline. Its scores have not been validated for production authentication or live caller decisions.

Only load trusted local `joblib` artifacts. Joblib uses pickle-based deserialization and can execute code. Keep recordings, datasets, models and experiment outputs private.

Report suspected vulnerabilities privately to the repository owner. Avoid including recordings, credentials or model files in public issues.
