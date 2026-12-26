"""Generate the PRD-aligned VoiceShield document set."""
from pathlib import Path
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs"
OUT.mkdir(exist_ok=True)

def document(title, landscape=False):
    d = Document()
    s = d.sections[0]
    if landscape:
        s.orientation = WD_ORIENT.LANDSCAPE
        s.page_width, s.page_height = Inches(11.7), Inches(8.3)
        s.left_margin = s.right_margin = Inches(.75)
        s.top_margin = s.bottom_margin = Inches(.7)
    else:
        s.page_width, s.page_height = Inches(8.5), Inches(11)
        s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1)
    for style in d.styles:
        if style.type == 1:
            style.font.name = "Times New Roman"
            style.font.color.rgb = RGBColor.from_string("000000")
            fonts = style.element.xpath("./w:rPr/w:rFonts")
            if fonts:
                for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                    fonts[0].attrib.pop(qn("w:"+attr), None)
    normal = d.styles["Normal"]
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.1
    d.styles["Title"].font.size = Pt(19)
    d.styles["Heading 1"].font.size = Pt(15)
    d.styles["Heading 2"].font.size = Pt(13)
    for b in d.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
        b.set(qn("w:val"), "nil")
    footer = s.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run("VoiceShield  |  ")
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    footer._p.append(field)
    d.add_paragraph(title, "Title")
    return d

def p(d, text):
    d.add_paragraph(text)
def h(d, text):
    d.add_heading(text, level=1)
def sub(d, text):
    d.add_heading(text, level=2)
def table(d, headers, rows, widths=None, size=10):
    t = d.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.autofit = False
    if widths:
        for col, width in zip(t.columns, widths):
            col.width = Inches(width)
    for idx, value in enumerate(headers):
        cell = t.rows[0].cells[idx]
        cell.text = value
        sh = OxmlElement("w:shd")
        sh.set(qn("w:fill"), "DCE8F1")
        cell._tc.get_or_add_tcPr().append(sh)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    for row in rows:
        cells = t.add_row().cells
        for cell, value in zip(cells, row):
            cell.text = str(value)
    for i, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for j, cell in enumerate(row.cells):
            if widths:
                cell.width = Inches(widths[j])
            for para in cell.paragraphs:
                para.paragraph_format.space_after = Pt(3)
                para.paragraph_format.line_spacing = 1.05
                for run in para.runs:
                    run.font.size = Pt(size)
                    run.bold = i == 0
    d.add_paragraph().paragraph_format.space_after = Pt(0)
    return t
def save(d, name):
    d.save(OUT / name)

REQUIREMENTS = [
("FR01", "Validate protocol rows", "Parse five whitespace-separated fields and require bonafide or spoof labels. Reject malformed rows and duplicate utterance IDs.", "3"),
("FR02", "Resolve audio", "Resolve each utterance ID to one FLAC file under its configured split directory. Reject missing files and overlapping split IDs. Ignore extra files.", "3"),
("FR03", "Report split statistics", "Report row, label and attack counts and speaker overlap for train, development and evaluation. Review overlap against the speaker-disjoint LA design.", "3"),
("FR04", "Decode audio", "Read WAV or FLAC as floating-point PCM, average channels to mono, resample with polyphase filtering to 16 kHz and reject empty, unreadable or non-finite input.", "4"),
("FR05", "Frame audio", "Zero-pad clips shorter than 25 ms. Use complete 25 ms Hamming frames with 10 ms hops thereafter and a 512-point FFT.", "4"),
("FR06", "Extract LFCC", "Apply 40 triangular filters uniformly spaced from 0 Hz to Nyquist to the one-sided power spectrum. Floor energies at 1e-10, take natural logs and retain the first 20 orthonormal DCT-II coefficients including c0.", "4"),
("FR07", "Share features", "Return finite float32 arrays shaped frames by coefficients. Use the same extractor for training, development, evaluation and prediction.", "4"),
("FR08", "Sample training frames", "Select at most 100 uniformly spaced frames per training utterance and use a seeded bounded per-class reservoir capped at 200,000 frames.", "4"),
("FR09", "Fit detector", "Fit one diagonal GMM per class using training frames only. Defaults are 16 components, seed 42, reg_covar 1e-6 and at most 100 iterations. Require more frames than components per class.", "4"),
("FR10", "Score utterances", "Score all frames at inference. Subtract mean spoof log likelihood from mean bonafide log likelihood. Higher values favor bonafide.", "4"),
("FR11", "Calibrate threshold", "Use development scores only. Sweep distinct finite observed scores with score >= threshold. Minimize absolute FPR minus FNR, then mean error, then prefer the higher threshold.", "5"),
("FR12", "Freeze run", "Save the resolved configuration, both GMMs, feature fingerprint, threshold and selection rule, development scores and a manifest with versions, protocol digests, counts, seed and fit metadata.", "5"),
("FR13", "Evaluate frozen detector", "Load the saved configuration, model and threshold. Score every evaluation protocol row once without fitting or tuning. Reject protocol changes and require overwrite for existing evaluation outputs.", "5"),
("FR14", "Compute ROC and EER", "Treat bonafide as positive. Calculate ROC from raw scores and linearly interpolate the FPR/FNR crossing for evaluation EER. Report EER as a percentage.", "5"),
("FR15", "Report operating errors", "At the frozen threshold report labeled confusion counts, spoof recall, spoof acceptance and genuine rejection rates with trial totals.", "5"),
("FR16", "Analyze attacks", "For each evaluation spoof attack ID report trial count, accepted spoof count and acceptance rate. Identify example false accepts and false rejects from scored rows.", "5"),
("FR17", "Write artifacts", "Write evaluation scores, metrics JSON, attack breakdown CSV, ROC and confusion matrix figures and an error analysis. Score rows include split, utterance, speaker, attack, label, score and prediction.", "5"),
("FR18", "Predict one clip", "Load a trusted saved run and output file, prediction, raw score and frozen threshold as JSON for a WAV or FLAC clip.", "2, 5"),
("FR19", "Handle failures", "Surface actionable errors and return a nonzero CLI status for invalid inputs, missing files or invalid run artifacts. Do not silently skip failed utterances.", "2, 3"),
("FR20", "Separate smoke runs", "Use a fresh run directory for each experiment. Label synthetic smoke runs separately from baseline runs and keep local data, caches and outputs outside version control.", "4, 5"),
]

def srs():
    d=document("VoiceShield Software Requirements Specification")
    p(d,"Version 1.0. Scope and acceptance criteria derived from PRD.md. The specification describes a CPU command-line baseline for the semester dissertation.")
    h(d,"1. Purpose and scope")
    p(d,"VoiceShield classifies a recorded speech clip as bonafide or spoof and returns a raw score. The research question concerns performance on the official ASVspoof 2019 Logical Access evaluation split. The two class-conditional GMMs form one detector.")
    p(d,"The scope excludes speaker identity, live caller verification, replay detection, images, video, other datasets, ensembles and web dashboards. The wider layered defense is dissertation context. Report a baseline implementation and error analysis. Exact official-baseline parity has not been established.")
    h(d,"2. Users and operating environment")
    p(d,"The researcher or CLI operator supplies a configuration, local dataset root, run directory or audio path. The implementation runs on a CPU with Python 3.11 or newer and the dependencies in requirements.txt. The official dataset is obtained separately under its applicable terms.")
    h(d,"3. Functional requirements")
    table(d,["ID and function","Required behavior","PRD §"],[(a+"  "+b,c,e) for a,b,c,e in REQUIREMENTS],[1.45,4.35,.7])
    h(d,"4. Interfaces and data")
    table(d,["Interface","Input and output"],[
        ("validate-data","--config and --data-root. Returns split statistics and overlap information."),
        ("train","--config, --data-root and --run-dir. Fits on train and calibrates on development. Optional --run-type smoke labels a synthetic run."),
        ("evaluate","--data-root and --run-dir. Uses the frozen run. --overwrite permits replacement of evaluation outputs."),
        ("predict","--run-dir and --audio. Returns JSON with file, prediction, score and threshold.")
    ],[1.5,5])
    p(d,"The protocol fields are speaker ID, utterance ID, unused field, attack ID and label. The labeled evaluation key is required for metrics. Audio paths derive from protocol IDs and split directories. Extra audio files do not create trials.")
    h(d,"5. Data and processing constraints")
    p(d,"Training fits the GMMs using train only. Development selects the operating threshold. Evaluation measures the frozen detector and must remain outside tuning. Prediction and evaluation score every available LFCC frame. The threshold comparison is inclusive.")
    p(d,"Confusion matrices use true labels as rows and predicted labels as columns, ordered bonafide then spoof. FPR is spoof acceptance and FNR is genuine rejection. Curve-based EER is distinct from errors at the development threshold. t-DCF requires speaker-verification scores and stays outside the default workflow.")
    h(d,"6. Data dictionary")
    table(d,["Record or field","Definition and constraint"],[
        ("Protocol record","One labeled trial with split, speaker ID, utterance ID, unused field, attack ID, label and resolved FLAC path. Utterance IDs must be unique within and across splits."),
        ("Label and attack ID","Label is bonafide or spoof. Attack ID comes from the protocol. The dash may appear for genuine speech."),
        ("LFCC matrix","Finite float32 array with shape [frames, 20] under the baseline configuration. Short clips produce one padded frame."),
        ("Raw score","Finite scalar equal to mean genuine log likelihood minus mean spoof log likelihood. A higher value favors bonafide."),
        ("Threshold","Finite observed development score selected by the stated rule. Score at or above the threshold yields bonafide."),
        ("Score CSV","Split, utterance_id, speaker_id, attack_id, label, score and prediction. Development and evaluation rows are written separately."),
        ("Attack summary","Attack ID, spoof trial count, accepted spoof count and acceptance rate. Count only rows labeled spoof."),
        ("Run manifest","Run type, Python and dependency versions, protocol digests, split statistics, seed, feature fingerprint and per-class fit metadata.")
    ],[1.55,4.95])
    h(d,"7. Decision and error calculations")
    p(d,"For a feature matrix X with frames x_t, compute the mean of log p(x_t | bonafide) minus the mean of log p(x_t | spoof). The decision is bonafide when score >= threshold and spoof otherwise.")
    p(d,"At each candidate development threshold, FPR is accepted spoof divided by all spoof trials. FNR is rejected genuine divided by all genuine trials. Select the threshold with minimum absolute difference, then minimum average error, then the highest threshold. The evaluation ROC sweeps scores independently of this frozen operating point.")
    p(d,"For EER, interpolate linearly between adjacent ROC points where FPR minus FNR changes sign. A crossing on a point uses that point directly. Spoof recall is one minus FPR. Report rates as fractions unless a field explicitly uses percent.")
    h(d,"8. Quality and acceptance criteria")
    table(d,["ID","Criterion","Verification"],[
        ("QR01","Reproducibility","Record seed, settings, dependency versions, protocol hashes and convergence state. Repeat the fixture sampling with the same seed."),
        ("QR02","Numerical validity","Reject non-finite input and scores. LFCC output must have the configured dimension and float32 dtype."),
        ("QR03","Split integrity","Reject duplicate and overlapping utterance IDs. Confirm evaluation rows reconcile with the protocol and attack totals."),
        ("QR04","Operational safety","Load joblib artifacts only from trusted local runs. Preserve existing evaluation outputs unless overwrite is requested."),
        ("QR05","Reporting integrity","Use actual computed metrics and identify smoke runs. Real-call performance requires separate testing.")
    ],[.7,1.45,4.35])
    h(d,"9. Acceptance and references")
    p(d,"Acceptance requires fixture tests, a synthetic end-to-end smoke run and, when the official labeled dataset is available, a full validation, training and evaluation run. Report the official results from saved artifacts and state limitations. The official benchmark remains pending until that run is completed.")
    p(d,"Source: PRD.md, sections 1–8. The PRD links the ASVspoof 2019 challenge and evaluation plan. The project uses the PRD’s specified static LFCC configuration.")
    save(d,"01_SRS.docx")

def diagrams():
    d=document("VoiceShield System Design Diagrams",landscape=True)
    p(d,"The diagrams describe the CLI, file-based data and processing boundaries specified in PRD.md.")
    h(d,"1. Context data-flow diagram")
    d.add_picture(str(OUT/"diagrams/dfd_context.png"),width=Inches(8.4))
    p(d,"Figure 1. The researcher supplies commands and paths. VoiceShield returns validation results, run artifacts, evaluation outputs or prediction JSON.")
    d.add_page_break()
    h(d,"2. Level 1 data-flow diagram")
    d.add_picture(str(OUT/"diagrams/dfd_level1.png"),width=Inches(6.5))
    p(d,"Figure 2. Numbered flows connect validation, feature extraction, fitting and scoring.")
    table(d,["Flow","Data","Flow","Data"],[
        ("F1","Commands and paths","F6","Model, threshold and settings"),
        ("F2","Protocol rows","F7","Evaluation or clip features"),
        ("F3","Validated records and paths","F8","Frozen detector"),
        ("F4","Audio samples","F9","Evaluation files"),
        ("F5","Train and development features","F10","Results to operator")
    ],[.6,4,.6,4],size=10)
    d.add_page_break()
    h(d,"3. Logical entity relationship diagram")
    d.add_picture(str(OUT/"diagrams/logical_erd.png"),width=Inches(7.2))
    p(d,"Figure 3. Keys and cardinalities describe logical records across files. RUN is identified by its directory. A score belongs to one run and one protocol record. Attack summaries aggregate evaluation spoof scores by attack ID. The implementation uses files and in-memory records.")
    d.add_page_break()
    h(d,"4. UML use case diagram")
    d.add_picture(str(OUT/"diagrams/use_cases.png"),width=Inches(8.2))
    p(d,"Figure 4. The researcher operates the CLI. The boundary contains the four user-facing operations. Associations show participation in each use case.")
    d.add_page_break()
    h(d,"5. Use case specifications")
    table(d,["Use case","Precondition and main flow","Alternate and postcondition"],[
        ("UC01 Validate dataset","Provide a config and data root. Read protocols, resolve audio, check IDs and summarize splits.","Invalid rows, missing files or overlapping IDs cause failure. Valid input yields split counts and speaker overlap."),
        ("UC02 Train and calibrate","Provide validated data and a fresh run directory. Extract train frames, fit both GMMs, score development and freeze the threshold.","Insufficient frames or decoding errors stop the run. A successful run contains the saved detector and development scores."),
        ("UC03 Evaluate","Provide a saved run and matching labeled protocols. Score evaluation rows and write metrics, plots and attack counts.","Existing outputs require --overwrite. Changed protocols or invalid audio stop evaluation."),
        ("UC04 Predict","Provide a trusted run and a WAV or FLAC path. Decode, extract, score and compare with the threshold.","Invalid audio or run files cause a nonzero exit. Success returns prediction JSON.")
    ],[1.5,4.2,4.4],size=11)
    p(d,"Diagram sources are in docs/diagrams. Mermaid sources cover the DFDs and logical ERD. The PlantUML source provides an editable UML use case diagram.")
    save(d,"02_System_Design_Diagrams.docx")

def verification():
    d=document("VoiceShield Verification and Traceability")
    p(d,"This plan maps PRD requirements to checks. Fixture tests establish behavior on generated inputs. Official dataset acceptance requires a separate full run.")
    h(d,"1. Verification approach")
    p(d,"Run pytest from the project root after installation. The synthetic smoke script exercises training, evaluation and prediction with separate generated partitions. Review convergence warnings and the saved manifest before interpreting results.")
    h(d,"2. Requirements traceability")
    mapping = [
        ("FR01–FR03","test_dataset.py","Valid rows, invalid labels, duplicates, missing files and split overlap."),
        ("FR04–FR07","test_features.py","Stereo resampling, short clips, deterministic shape and invalid inputs."),
        ("FR08–FR10","test_model.py","Seeded reservoir cap, score direction and save/load parity."),
        ("FR11, FR14","test_metrics.py","Perfect separation, tied scores and interpolated crossing."),
        ("FR12–FR13","test_cli.py","Train, evaluate, overwrite protection and output reconciliation."),
        ("FR15–FR17","test_metrics.py and test_cli.py","Confusion totals, attack counts and output files."),
        ("FR18–FR19","test_cli.py","Prediction JSON and missing audio failure."),
        ("FR20","scripts/smoke_test.py","Fresh directory and smoke run type."),
        ("QR01–QR05","Configuration, model and CLI tests plus manifest review","Check reproducibility, validity, split integrity, overwrite protection and reporting.")
    ]
    table(d,["Requirement","Evidence location","Check"],mapping,[1.1,2.2,3.2])
    h(d,"3. Acceptance cases")
    table(d,["Case","Procedure and expected result"],[
        ("AT01","Validate the official root. Compare row and label counts with the labeled keys. Check speaker overlap and investigate any nonempty result."),
        ("AT02","Train in a fresh directory. Confirm the manifest contains frame counts, seed, versions and convergence. Confirm threshold.json comes from development scores."),
        ("AT03","Evaluate the frozen run. Verify one score per evaluation row and that accepted spoof counts sum to the spoof false accepts."),
        ("AT04","Check confusion counts against score >= threshold. Confirm EER is reported separately as a percentage and inspect the ROC and confusion figures."),
        ("AT05","Predict a local WAV or FLAC file. Compare the score with the corresponding score row when the same file is part of the scored split."),
        ("AT06","Review attack_breakdown.csv and error_analysis.md. Confirm example IDs exist in eval_scores.csv and state limits for real calls.")
    ],[1,5.5])
    h(d,"4. Evidence status")
    p(d,"Local verification on Python 3.12.16 completed with 15 passing tests. Three convergence warnings occurred in the small synthetic fitting tests. The separate smoke run completed training, evaluation and CLI prediction using generated tones. Its manifest is in runs/smoke-py312/run.")
    p(d,"The repository includes fixture tests and a synthetic smoke workflow. A smoke model demonstrates plumbing only. Official ASVspoof 2019 LA results, dissertation performance claims and real-call performance remain unverified until the corresponding data and runs are available.")
    p(d,"Record the test command, Python version, dependency versions, warnings, run directory and protocol hashes with the evidence. Use metrics from the official run for the dissertation.")
    save(d,"03_Verification_and_Traceability.docx")

def runbook():
    d=document("VoiceShield Operations and Experiment Guide")
    p(d,"Use this guide to install the CPU CLI, run the smoke test and conduct the PRD’s official LA experiment.")
    h(d,"1. Installation")
    p(d,"Install Python 3.11 or newer. From the repository root in PowerShell create and activate a virtual environment, install pinned dependencies and install the package in editable mode.")
    code(d,"python -m venv .venv\n.\\.venv\\Scripts\\Activate.ps1\npython -m pip install -r requirements.txt\npython -m pip install --no-deps -e .\npython -m pytest -q")
    p(d,"On macOS or Linux activate with source .venv/bin/activate. The test suite uses generated fixtures.")
    h(d,"2. Smoke test")
    code(d,"python scripts/smoke_test.py --work-dir runs/smoke-demo")
    p(d,"Choose a fresh work directory. The script generates tones, trains a small detector and evaluates and predicts on synthetic data. Inspect the run manifest and outputs. These results do not measure speech detection accuracy.")
    h(d,"3. Prepare the official dataset")
    p(d,"Obtain ASVspoof 2019 LA from the challenge site and review its terms. Extract the train, development and evaluation FLAC folders and the labeled CM protocols. Point data-root at the directory containing the split folders. Adjust the paths in configs/baseline.toml if the release layout differs.")
    code(d,"ASVspoof2019_LA_train/flac/\nASVspoof2019_LA_dev/flac/\nASVspoof2019_LA_eval/flac/\nASVspoof2019_LA_cm_protocols/\n  ASVspoof2019.LA.cm.train.trn.txt\n  ASVspoof2019.LA.cm.dev.trl.txt\n  ASVspoof2019.LA.cm.eval.trl.txt")
    p(d,"The protocol must contain five fields and a bonafide or spoof label. Obtain the labeled evaluation key if the available trial list is unlabeled. Evaluation metrics require labels.")
    h(d,"4. Validate and train")
    code(d,"voiceshield validate-data --config configs/baseline.toml --data-root data/ASVspoof2019_LA\nvoiceshield train --config configs/baseline.toml --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001")
    p(d,"Review counts and speaker overlap before training. Training uses the train split for fitting and development for threshold selection. A fresh directory is required. Full CPU training may take substantial time.")
    h(d,"5. Evaluate and predict")
    code(d,"voiceshield evaluate --data-root data/ASVspoof2019_LA --run-dir runs/baseline-001\nvoiceshield predict --run-dir runs/baseline-001 --audio sample.wav")
    p(d,"Evaluation checks protocol hashes and uses the frozen threshold. Add --overwrite only when replacing existing evaluation outputs is intended. Prediction returns a raw log-likelihood difference, a label and the threshold.")
    h(d,"6. Review the outputs")
    table(d,["Artifact","Purpose"],[
        ("run_config.toml and model.joblib","Frozen feature settings and fitted GMMs. Load only trusted local joblib files."),
        ("threshold.json and run_manifest.json","Threshold rule, versions, protocol hashes, counts and convergence."),
        ("dev_scores.csv and eval_scores.csv","One row per scored utterance, including labels and predictions."),
        ("metrics.json and attack_breakdown.csv","EER, fixed-threshold counts and rates, and per-attack spoof acceptance."),
        ("roc.png and confusion_matrix.png","Evaluation ROC and confusion counts at the development threshold."),
        ("error_analysis.md","Highest acceptance rates and example false accepts and rejects.")
    ],[2.45,4.05])
    h(d,"7. Troubleshooting and reporting")
    p(d,"For missing audio, check the root and protocol IDs. For invalid labels, obtain the labeled CM key. For insufficient training frames, check both classes and component count. If a fit does not converge, record the warning and review the development-only configuration before a new run.")
    p(d,"Use the official evaluation metrics only after completing the full run. Report the EER, fixed-threshold errors, attack counts and limitations. Do not tune on evaluation data or interpret raw scores as probabilities. Real calls and unseen attacks require separate testing.")
    save(d,"04_Operations_and_Experiment_Guide.docx")

def use_case_specs():
    d=document("VoiceShield Use Case Specifications")
    p(d,"These scenarios refine the four CLI operations in the system design diagrams. The primary actor for each scenario is the researcher or CLI operator.")
    cases=[
        ("UC01 Validate dataset","FR01–FR03",
         "A local labeled LA dataset and a valid TOML configuration are available.",
         "The operator runs validate-data with a configuration and data root.",
         ["Load and validate the configuration.",
          "Read the train, development and evaluation protocols.",
          "Resolve each utterance ID to a FLAC file and check labels and duplicate IDs.",
          "Check split overlap and calculate counts and speaker overlap.",
          "Return the split summary as JSON."],
         "A missing file, invalid label or overlapping ID stops validation with a nonzero exit. Review speaker overlap against the official split design.",
         "The operator has a validation summary or an actionable error. No model is fitted."),
        ("UC02 Train and calibrate","FR04–FR12, FR20",
         "The dataset validates, both classes are present and the run directory does not exist.",
         "The operator runs train with a config, data root and fresh run directory.",
         ["Validate split metadata and initialize seeded class reservoirs.",
          "Decode training audio and extract static LFCC frames.",
          "Select uniformly spaced frames per utterance and retain the bounded per-class sample.",
          "Fit one diagonal GMM per class using training frames.",
          "Score development utterances and select the threshold using the PRD rule.",
          "Save the detector, configuration, threshold, development scores and manifest."],
         "A decoding failure, insufficient class frames or an existing run directory stops the command. Review convergence warnings in the fit metadata.",
         "A trusted run contains a frozen detector and a development threshold."),
        ("UC03 Evaluate frozen detector","FR13–FR17",
         "A trusted saved run and matching labeled evaluation protocols and audio are available.",
         "The operator runs evaluate with the run directory and data root.",
         ["Load the saved configuration, GMMs and threshold.",
          "Validate the dataset and compare protocol digests with the run manifest.",
          "Extract LFCCs and score each evaluation utterance once.",
          "Calculate ROC, interpolated EER and confusion counts at the frozen threshold.",
          "Aggregate spoof acceptance by attack ID.",
          "Write score CSV, metrics, figures and error analysis."],
         "A changed protocol, invalid audio or missing artifact stops evaluation. Existing outputs require the explicit overwrite option.",
         "Evaluation outputs reconcile with the labeled protocol. The detector and threshold remain unchanged."),
        ("UC04 Predict one clip","FR18–FR19",
         "A trusted run and a readable WAV or FLAC clip are available.",
         "The operator runs predict with the run directory and audio path.",
         ["Load the saved configuration, detector and threshold.",
          "Decode the clip, average channels and resample if required.",
          "Extract all LFCC frames with the saved configuration.",
          "Compute the mean genuine minus mean spoof log likelihood.",
          "Compare the score with the threshold and return JSON."],
         "A missing, empty, unreadable or non-finite clip causes a nonzero exit. An invalid run also causes failure.",
         "The JSON contains file, prediction, score and threshold. The raw score is not a probability.")
    ]
    for title, req, pre, trigger, steps, alternate, post in cases:
        h(d,title)
        p(d,"Requirements "+req+".")
        p(d,"Preconditions. "+pre)
        p(d,"Trigger. "+trigger)
        sub(d,"Main flow")
        for step in steps:
            d.add_paragraph(step,style="List Number")
        p(d,"Alternate flow. "+alternate)
        p(d,"Postcondition. "+post)
    save(d,"05_Use_Case_Specifications.docx")

def code(d, text):
    para = d.add_paragraph()
    run = para.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9)
    para.paragraph_format.line_spacing = 1.0

if __name__ == "__main__":
    srs()
    diagrams()
    verification()
    runbook()
    use_case_specs()
