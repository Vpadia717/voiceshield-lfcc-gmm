# VoiceShield documentation

All specifications derive from [PRD.md](../PRD.md). The scope is the CPU-based LFCC–GMM detector for ASVspoof 2019 Logical Access.

| Document | Purpose |
|---|---|
| [01 SRS](01_SRS.docx) | Scope, functional requirements, interfaces, data dictionary, calculations and acceptance criteria |
| [02 System design diagrams](02_System_Design_Diagrams.docx) | Context and level 1 DFD, logical ERD, UML use case diagram and flow definitions |
| [03 Verification and traceability](03_Verification_and_Traceability.docx) | Requirement-to-test mapping and official-run acceptance cases |
| [04 Operations and experiment guide](04_Operations_and_Experiment_Guide.docx) | Installation, dataset preparation, commands, output interpretation and troubleshooting |
| [05 Use case specifications](05_Use_Case_Specifications.docx) | Preconditions, triggers, main and alternate flows, and postconditions |

The [diagram folder](diagrams/) contains PNG figures and editable Mermaid and PlantUML sources. The ERD describes logical records in files and memory. The implementation has no database service.

## Regenerate documents

Install the optional documentation dependencies with `python -m pip install -r requirements-docs.txt`. From the repository root run `python scripts/build_diagrams.py` followed by `python scripts/build_documents.py`. The scripts replace the generated figures and Word documents.

## Evidence

Run `python -m pytest -q` and `python scripts/smoke_test.py --work-dir runs/smoke-new` after installing the project. Official benchmark evidence requires the separately obtained labeled ASVspoof 2019 LA dataset and a full run. Synthetic results cannot establish speech detection accuracy.
