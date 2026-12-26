"""Build PRD-aligned diagram figures and editable Mermaid sources."""
from pathlib import Path
from math import atan2, cos, sin, pi
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)
INK = "#17334d"
BLUE = "#e8f2fa"
GREEN = "#e8f4ed"
GOLD = "#fff2dc"
FONT_DIR = Path("C:/Windows/Fonts")
def font(size, bold=False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    try:
        return ImageFont.truetype(str(FONT_DIR / name), size)
    except OSError:
        try:
            return ImageFont.truetype("DejaVuSans.ttf", size)
        except OSError:
            return ImageFont.load_default(size=size)

class Canvas:
    def __init__(self, width, height):
        self.im = Image.new("RGB", (width, height), "white")
        self.d = ImageDraw.Draw(self.im)
    def text(self, pos, text, size=27, bold=False, fill=INK):
        self.d.multiline_text(pos, text, font=font(size, bold), fill=fill,
                              anchor="mm", align="center", spacing=5)
    def box(self, box, text, kind="box", fill=BLUE, size=27):
        fn = self.d.ellipse if kind == "ellipse" else self.d.rectangle
        fn(box, fill=fill, outline=INK, width=3)
        x1,y1,x2,y2 = box
        self.text(((x1+x2)/2,(y1+y2)/2), text, size)
    def arrow(self, points, label=None, at=None, head=True):
        self.d.line(points, fill=INK, width=4, joint="curve")
        if head:
            (x0,y0),(x,y) = points[-2:]
            angle = atan2(y-y0,x-x0)
            self.d.polygon([(x,y),(x-19*cos(angle-pi/7),y-19*sin(angle-pi/7)),
                            (x-19*cos(angle+pi/7),y-19*sin(angle+pi/7))],fill=INK)
        if label and at:
            f = font(24, True)
            bounds = self.d.textbbox(at, label, font=f, anchor="mm")
            self.d.rectangle((bounds[0]-7,bounds[1]-5,bounds[2]+7,bounds[3]+5),fill="white")
            self.d.text(at,label,font=f,fill=INK,anchor="mm")
    def store(self, box, text):
        x1,y1,x2,y2 = box
        self.d.rectangle(box,fill=GREEN)
        self.d.line((x1,y1,x2,y1),fill=INK,width=3)
        self.d.line((x1,y2,x2,y2),fill=INK,width=3)
        self.d.line((x1+16,y1,x1+16,y2),fill=INK,width=3)
        self.text(((x1+x2)/2+8,(y1+y2)/2),text,25)
    def save(self, name):
        self.im.save(OUT / (name + ".png"))

def context():
    c=Canvas(1500,620)
    c.box((55,220,365,400),"Researcher /\nCLI operator",fill=GOLD)
    c.box((650,145,1390,475),"0  VoiceShield\nLFCC–GMM detection system","ellipse")
    c.arrow([(365,265),(710,265)],"Inputs",(515,265))
    c.arrow([(710,355),(365,355)],"Outputs",(515,355))
    c.text((750,65),"Context DFD",32,True)
    c.text((750,550),"Inputs include configuration, dataset location, commands and audio path.\nOutputs include validation, run artifacts, evaluation and prediction JSON.",23)
    c.save("dfd_context")

def level_one():
    c=Canvas(1700,1080)
    c.box((620,25,1080,115),"Researcher / CLI operator",fill=GOLD,size=25)
    c.box((80,220,510,390),"1.0\nValidate inputs","ellipse")
    c.box((650,220,1080,390),"2.0\nDecode and extract LFCC","ellipse",size=25)
    c.box((1220,220,1650,390),"3.0\nFit and calibrate","ellipse")
    c.box((650,700,1080,870),"4.0\nScore and report","ellipse")
    c.store((80,505,510,595),"D1  LA protocols\nand audio files")
    c.store((1220,505,1650,595),"D2  Frozen run\nmodel and settings")
    c.store((80,915,510,1005),"D3  Evaluation\noutput files")
    c.arrow([(620,70),(295,70),(295,220)],"F1",(420,70))
    c.arrow([(295,505),(295,390)],"F2",(295,450))
    c.arrow([(510,300),(650,300)],"F3",(580,300))
    c.arrow([(510,550),(590,550),(590,360),(650,360)],"F4",(590,465))
    c.arrow([(1080,300),(1220,300)],"F5",(1150,300))
    c.arrow([(1435,390),(1435,505)],"F6",(1435,450))
    c.arrow([(865,390),(865,700)],"F7",(865,565))
    c.arrow([(1220,550),(1160,550),(1160,785),(1080,785)],"F8",(1160,660))
    c.arrow([(650,785),(295,785),(295,915)],"F9",(460,785))
    c.arrow([(1050,820),(1120,820),(1120,150),(1000,150),(1000,115)],"F10",(1120,470))
    c.text((850,1020),"Level 1 DFD  |  Flow definitions accompany the figure.",24)
    c.save("dfd_level1")

def use_case():
    c=Canvas(1500,850)
    c.d.rectangle((465,55,1430,785),outline=INK,width=4)
    c.text((950,90),"VoiceShield",32,True)
    # UML actor
    c.d.ellipse((150,290,210,350),outline=INK,width=4)
    c.d.line([(180,350),(180,465),(115,545)],fill=INK,width=4)
    c.d.line([(180,465),(245,545)],fill=INK,width=4)
    c.d.line([(110,395),(250,395)],fill=INK,width=4)
    c.text((180,595),"Researcher /\nCLI operator",26,True)
    for y,label in [(200,"Validate dataset"),(365,"Train and calibrate"),
                    (530,"Evaluate frozen detector"),(695,"Predict one clip")]:
        c.arrow([(250,395),(390,395),(540,y),(650,y)],head=False)
        c.box((650,y-52,1300,y+52),label,"ellipse",size=27)
    c.save("use_cases")

def erd():
    c=Canvas(1700,1050)
    def entity(box,title,fields):
        x1,y1,x2,y2=box
        c.d.rectangle(box,fill="white",outline=INK,width=3)
        c.d.rectangle((x1,y1,x2,y1+55),fill=BLUE,outline=INK,width=3)
        c.text(((x1+x2)/2,y1+28),title,27,True)
        for i,line in enumerate(fields):
            c.d.text((x1+18,y1+70+i*38),line,font=font(23),fill=INK)
    entity((600,30,1100,270),"RUN",["PK  run_dir","run_type","feature_hash","threshold"])
    entity((40,610,550,1000),"PROTOCOL_RECORD",["PK  split + utterance_id","speaker_id","attack_id","label","audio_path"])
    entity((650,420,1160,920),"UTTERANCE_SCORE",["PK  run_dir + split + utterance_id","FK  run_dir","FK  split + utterance_id","score","prediction"])
    entity((1250,420,1680,830),"ATTACK_SUMMARY",["PK  run_dir + attack_id","FK  run_dir","spoof_trials","accepted_spoofs","acceptance_rate"])
    c.arrow([(850,270),(850,420)],"1 : 0..*", (850,345),head=False)
    c.arrow([(550,740),(650,740)],"1 : 0..*", (600,705),head=False)
    c.arrow([(1100,140),(1465,140),(1465,420)],"1 : 0..*", (1465,280),head=False)
    c.save("logical_erd")

SOURCES = {
"dfd_context": """flowchart LR
  R[Researcher / CLI operator] -->|Commands, config, dataset and audio paths| V((0 VoiceShield))
  V -->|Validation, run artifacts, evaluation, prediction JSON| R
""",
"dfd_level1": """flowchart LR
  R[Researcher / CLI operator] -->|F1 commands and paths| P1((1.0 Validate inputs))
  D1[(D1 LA protocols and audio)] -->|F2 protocol rows| P1
  P1 -->|F3 validated records| P2((2.0 Decode and extract LFCC))
  D1 -->|F4 audio| P2
  P2 -->|F5 train and dev features| P3((3.0 Fit and calibrate))
  P3 -->|F6 model, threshold, config| D2[(D2 Frozen run)]
  P2 -->|F7 evaluation or clip features| P4((4.0 Score and report))
  D2 -->|F8 frozen detector| P4
  P4 -->|F9 evaluation files| D3[(D3 Evaluation outputs)]
  P4 -->|F10 results| R
""",
"logical_erd": """erDiagram
  RUN ||--o{ UTTERANCE_SCORE : produces
  PROTOCOL_RECORD ||--o{ UTTERANCE_SCORE : identifies
  RUN ||--o{ ATTACK_SUMMARY : produces
  RUN {
    string run_dir PK
    string run_type
    string feature_hash
    float threshold
  }
  PROTOCOL_RECORD {
    string split PK
    string utterance_id PK
    string speaker_id
    string attack_id
    string label
    string audio_path
  }
  UTTERANCE_SCORE {
    string run_dir PK,FK
    string split PK,FK
    string utterance_id PK,FK
    float score
    string prediction
  }
  ATTACK_SUMMARY {
    string run_dir PK,FK
    string attack_id PK
    int spoof_trials
    int accepted_spoofs
    float acceptance_rate
  }
""",
"use_cases": """flowchart LR
  R((Researcher / CLI operator))
  subgraph VoiceShield
    V([Validate dataset])
    T([Train and calibrate])
    E([Evaluate frozen detector])
    P([Predict one clip])
  end
  R --- V
  R --- T
  R --- E
  R --- P
""",
}
if __name__ == "__main__":
    context()
    level_one()
    use_case()
    erd()
    for name, source in SOURCES.items():
        (OUT / (name + ".mmd")).write_text(source, encoding="utf-8")
    (OUT / "use_cases.puml").write_text("""@startuml
left to right direction
actor "Researcher / CLI operator" as R
rectangle VoiceShield {
  usecase "Validate dataset" as V
  usecase "Train and calibrate" as T
  usecase "Evaluate frozen detector" as E
  usecase "Predict one clip" as P
}
R -- V
R -- T
R -- E
R -- P
@enduml
""", encoding="utf-8")
