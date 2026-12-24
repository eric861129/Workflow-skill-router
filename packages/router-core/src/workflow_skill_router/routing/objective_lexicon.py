"""任務目標分類所用的詞彙；只放資料，判斷邏輯在 objective_actions。

動作分成六個階段家族，各自對應不同類型的主導 Skill。新增詞彙時請放進語意最接近的
家族，不要為單一句子加入特例。
"""

from __future__ import annotations


ANALYZE = "analyze"
PLAN = "plan"
IMPLEMENT = "implement"
TEST = "test"
DOCUMENT = "document"
RELEASE = "release"


def _index(table: dict[str, str]) -> dict[str, str]:
    return {word: family for family, words in table.items() for word in words.split()}


# --- English -----------------------------------------------------------------

ENGLISH_VERBS = _index({
    ANALYZE: """
        analyze analyse assess audit benchmark compare diagnose evaluate examine explore
        investigate measure profile reproduce research review spike study survey triage
    """,
    PLAN: """
        architect brainstorm design outline plan propose prototype scope sketch wireframe
    """,
    IMPLEMENT: """
        automate bootstrap build bump cache change clean code configure consolidate convert
        debug delete develop disable enable encrypt expose extract fix harden implement
        improve install instrument integrate introduce localize merge migrate modernize move
        optimise optimize patch port provision reduce refactor remove rename repair replace
        resolve restructure rewrite rework scaffold setup simplify split swap train translate
        tune upgrade wire
    """,
    TEST: "test validate verify",
    DOCUMENT: "document",
    RELEASE: "deploy launch publish release ship",
})

# 同時常當名詞的動詞；只有落在動詞位置才算動作。
ENGLISH_NOUN_VERBS = frozenset("""
    audit benchmark build cache change code debug deploy design document extract fix launch merge patch
    plan port profile prototype release research review rework scope setup sketch spike split
    study survey swap test train upgrade wireframe
""".split())

ENGLISH_NOUN_MODIFIERS = ENGLISH_NOUN_VERBS | frozenset("ci e2e integration lint staging unit".split())

# 階段由受詞決定的動詞：write tests 是測試，write a runbook 是文件。
# 值為受詞不是已知產物時的預設家族；None 表示不算階段。
ENGLISH_GENERIC_VERBS: dict[str, str | None] = {
    "add": IMPLEMENT, "create": IMPLEMENT, "make": IMPLEMENT, "update": IMPLEMENT,
    "write": IMPLEMENT, "cut": IMPLEMENT, "generate": IMPLEMENT, "extend": IMPLEMENT,
    "set": None, "deliver": None, "do": None, "draft": DOCUMENT, "give": None,
    "perform": None, "prepare": None, "produce": None, "put": None, "run": None,
}

ENGLISH_ARTIFACTS = _index({
    ANALYZE: "analysis audit benchmark investigation review",
    PLAN: """
        design mockup mockups plan proposal prototype rfc roadmap spec specification specs
        wireframe wireframes
    """,
    TEST: "coverage e2e pass test testing tests",
    DOCUMENT: """
        adr changelog doc docs documentation faq guide handbook manual notes playbook
        postmortem post-mortem readme report runbook summary tutorial walkthrough writeup
        write-up
    """,
    RELEASE: "deployment release rollout",
})

# 只憑最後一個字看不出來的產物。
ENGLISH_ARTIFACT_PHRASES = {("threat", "model"): PLAN, ("test", "suite"): TEST}

# (動詞, 後接片語, 家族)；片語前可夾帶受詞，例如 roll it out。
ENGLISH_PHRASAL_VERBS = (
    ("come", ("up", "with"), PLAN),
    ("map", ("out",), PLAN),
    ("draw", ("up",), PLAN),
    ("figure", ("out",), ANALYZE),
    ("find", ("out",), ANALYZE),
    ("look", ("into",), ANALYZE),
    ("dig", ("into",), ANALYZE),
    ("track", ("down",), ANALYZE),
    ("set", ("up",), IMPLEMENT),
    ("tidy", ("up",), IMPLEMENT),
    ("speed", ("up",), IMPLEMENT),
    ("pull", ("out",), IMPLEMENT),
    ("write", ("up",), DOCUMENT),
    ("roll", ("out",), RELEASE),
    ("go", ("live",), RELEASE),
)
# 必須相鄰的複合動詞；「load the test data」不是壓力測試。
ENGLISH_COMPOUND_VERBS = {
    ("load", "test"): TEST, ("smoke", "test"): TEST, ("stress", "test"): TEST,
}

# 緊接在動詞前、仍讓它保持祈使語氣的字。
ENGLISH_LEAD_WORDS = frozenset("""
    & + also actually afterwards and but finally first fully just kindly lastly later let's
    lets maybe next now or please pls plus properly quickly second then third
""".split())
ENGLISH_INFINITIVE_HEADS = frozenset("""
    aim asked goal going gonna has have help is like love me need needs ready remember
    time try trying us want wants
""".split())
ENGLISH_MODALS = frozenset("can can't could gotta must should will would".split())
# 「so we can deploy」「if you can test」說明目的或條件，不是要求的階段。
ENGLISH_SUBORDINATORS = frozenset("""
    because how if so that until when where which who why
""".split())
ENGLISH_NEGATORS = frozenset("""
    avoid don't dont doesn't doesnt never no not nor skip without
""".split())
ENGLISH_GERUND_LEADS = frozenset("after begin by finish finished help start starting".split())
ENGLISH_PASSIVE_REQUESTS = frozenset("get gets need needs want wants".split())
ENGLISH_DETERMINERS = frozenset("""
    a all an any both each every everything it its my new our some that the their them these
    this those whatever which your
""".split())
# 受詞在這些字之前結束，其後是修飾語。
ENGLISH_OBJECT_STOPS = frozenset("""
    about after around as at based because before behind by covering describing explaining for
    from in into of on showing so that then to under using via when where which while with
""".split())
# 句首的 build、test 等若接這些字，是名詞主語或複合名詞，不是動作。
ENGLISH_NOUN_FOLLOWERS = frozenset("""
    are branch breaks broke candidate cycle error errors failed failing fails failure failures
    flag flags had hangs has is job jobs keeps kept notes pipeline pipelines script scripts
    status step steps still suite suites tag tags takes time times token tokens took was were
""".split())

ENGLISH_SEQUENCE = (
    r"\b(?:then|after\s+(?:that|which)|afterwards|finally|lastly|followed\s+by|subsequently"
    r"|once\s+(?:that|it|this|everything|done|finished|complete)|when\s+(?:done|finished))\b"
    r"|(?:^|[,.;:!?\n]\s*|\band\s+)next\b(?=\s*,|\s+(?!\S+\s*$)[a-z])"
)
CHINESE_SEQUENCE = r"先|再|接著|然後|最後|隨後|接下來|下一步|(?:之|完成?|好)後"

# --- 繁體中文 -----------------------------------------------------------------

# 不論出現在子句何處都是動作（例如「把 A 換成 B」）。
CHINESE_VERBS = {
    ANALYZE: r"盤點|釐清|調查|排查|追查|診斷|稽核|健檢|檢討|評估|審查|重現|查出|查明|查清楚|查一下|找出(?=.{0,8}(?:原因|問題|瓶頸))|找到原因|看數據",
    PLAN: r"擬定|草擬|構思|整理成(?:需求)?規格",
    IMPLEMENT: (
        r"實作|修復|修掉|修好|修完|修正|改成|改用|改寫|改掉|改完|重構|重寫|搬到|搬去|搬完|遷移|遷到"
        r"|轉成|轉換|升級|替換|換成|換掉|換到|新增|加上|加入|建立|建置|架設|做出|做完|做成|做好|做一個"
        r"|串接|優化|移除|刪掉|刪除|調整|加密|合併|抽成|抽到|抽出|導入|補完|補齊|拆成|拆開|切版"
    ),
    TEST: r"壓測|實測",
    DOCUMENT: r"文件化",
    RELEASE: r"上架|發版|發一版|發個版|推上(?:正式|線)|推到(?:正式|production|prod)",
}

# 常當名詞的動作詞；必須在子句開頭或接在連接詞之後。
CHINESE_NOUN_VERBS = {
    ANALYZE: r"分析|研究|比較",
    PLAN: r"規劃|設計",
    IMPLEMENT: r"開發|整合|設定|處理|改(?!版|善|造|天|變)|拆(?!解)|搬",
    TEST: r"測試|驗證|驗收",
    RELEASE: r"部署|上線|發佈|發布|釋出",
}
CHINESE_LEAD_IN = (
    r"(?:^|請|麻煩|幫我|幫忙|協助|我要|我想|需要|要|想|先|再|再來|然後|接著|最後|並|並且|順便|也|還|還要"
    r"|去|來|做|跑|進行|開始|準備|直接|完|後|且|和|與|及|跟|到|一起|動手|一下)\s*$"
)
# 動作詞後面接這些字時，是修飾語或時間點，不是要求的動作。
CHINESE_MODIFIER_FOLLOWER = r"^(?:的(?!話)|前|之前|以前|時(?!間)|期間)"
# 常當名詞的動作詞接這些字時是複合名詞。
CHINESE_NOUN_FOLLOWER = (
    r"^(?:中|機|環境|帳號|資料(?!表|庫)|案例|報告|碼|信|稿|系統|師|書|檔|腳本|按鈕|頁"
    r"|平台|工具|文件|失敗|錯誤|模式|權限|紀錄|結果(?!$)|流程(?=的)|性"
    r"|一直|老是|總是|壞|太|很|跑|卡|掛|沒|不(?!同)|會(?!員|議|計)|有(?!沒有)|是(?!否))"
)
CHINESE_ROUTINE_OBJECT = r"^\s*(?:一個|個)?\s*(?:pr|pull request|branch|分支|commit)(?![a-z])"
CHINESE_HOW_CLAUSE = r"怎麼|如何|為什麼|為何|怎樣"
CHINESE_PAST_CLAUSE = r"^(?:自從|自)?(?:上週|上周|上個月|上次|昨天|前天|今天早上|最近|剛剛|剛)"

# 「寫、補、整理…」的階段由子句內的產物決定。
CHINESE_GENERIC_VERB = (
    r"撰寫|寫(?!死|入|法)|補上|補(?!完|齊|助)|產出|產生|整理|交(?!易|接|換)|提供|準備|給我|給(?=.{0,6}一份)"
    r"|附上|更新|製作|列出|提出|畫(?!面|素|質)|加上|新增|建立|做"
)
CHINESE_GENERIC_DEFAULT = {"撰寫": IMPLEMENT, "寫": IMPLEMENT, "更新": IMPLEMENT, "製作": IMPLEMENT}
CHINESE_ARTIFACTS = {
    PLAN: r"設計(?!文件|稿)|規格|原型|企劃|方案|\b(?:spec|rfc|wireframe|mockup)s?\b",
    TEST: r"測試(?!機|環境|帳號|資料|報告|案例|補)|\b(?:e2e|tests?)\b",
    DOCUMENT: (
        r"文件|手冊|指南|說明|報告|教學|筆記|文案"
        r"|\b(?:runbook|readme|docs?|changelog|adr|guide|report)\b"
    ),
    RELEASE: r"上線",
}
CHINESE_PROCESS_NOTES = r"流程$"
CHINESE_NEGATION = (
    r"(?:不要|不用|不必|不需要?|不得|無須|無需|沒有|先別|別|勿|不)(?:再|先|去|幫我|急著|另外)?\s*$"
)
CHINESE_COORDINATED_NEGATION = r"(?:不要|不用|不必|不需要|無須|無需|不|別|勿)[^,;。，；]{0,16}(?:或|和|及|與|跟)\s*$"

# --- 長期工作的結構訊號 -------------------------------------------------------

_COUNT = (
    r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d+|several|multiple|many"
    r"|all(?:\s+of)?|both|every|each|separate|different|various)"
)
_REPO = r"(?:repos?|repositor(?:y|ies)|codebases?)"
_ZH_COUNT = r"(?:[兩二三四五六七八九十百]+|\d+|好幾|多|幾|數|各|每|所有|全部|不同)"
_ZH_REPO = r"(?:repos?\b|repository|repositories|codebases?|儲存庫|倉庫|程式庫|專案)"
_PERIOD = r"(?:days?|weeks?|months?|quarters?|sprints?)"

STRUCTURAL_SIGNALS = {
    "cross-repo": (
        rf"\b(?:cross|multi)[-\s]?{_REPO}\b"
        rf"|\b{_COUNT}\s+(?:[a-z-]+\s+){{0,3}}{_REPO}\b"
        rf"|\b(?:per|across)\s+(?:[a-z-]+\s+){{0,2}}{_REPO}\b"
        rf"|跨\s*{_ZH_REPO}"
        rf"|{_ZH_COUNT}\s*(?:個|支|份)?(?:不同)?的?\s*{_ZH_REPO}"
        rf"|分(?:屬|散在?)(?:不同)?\s*{_ZH_REPO}"
    ),
    "resumable": (
        r"\bresumable\b|\blong[-\s]?running\b|(?<!\bthe )(?<!\ba )(?<!\bmy )\bresume\b"
        r"|\b(?:pick|picks|picking)\s+(?:\w+\s+){0,2}(?:back\s+)?up\b(?=.{0,16}\b(?:again|later|where|tomorrow|next)\b)"
        r"|\bpick\s+(?:it|this|things)\s+back\s+up\b"
        r"|\b(?:carry|carries|carrying|continue|continuing)\s+(?:on\s+)?(?:from|later|where|tomorrow)\b"
        r"|\bleft\s+off\b|\bnext\s+session\b|\btomorrow's\s+session\b"
        rf"|\b(?:between|across|multiple|several|many|over)\s+(?:\w+\s+){{0,2}}(?:sessions|conversations|sittings)\b"
        rf"|\bover\s+(?:the\s+)?(?:next|coming|following)\s+(?:[a-z]+\s+){{0,3}}{_PERIOD}\b"
        rf"|\b(?:multi|quarter|months?|year)[-\s](?:day|week|month|quarter|session|long)\b"
        r"|\b(?:track|save|saves|record|records|keep|persist)\s+(?:the\s+|our\s+|its\s+)?progress\b"
        r"|可續|續作|續做|接續|接手|接著做|接回來|繼續做|回來繼續|隨時(?:停|中斷)|中斷(?:後|之後|的地方)"
        r"|持續(?!整合|部署|交付|集成)|(?:保留|保存|記錄|追蹤|記住)(?:目前)?(?:的)?進度|做到哪|恢復(?:工作|任務|進度)"
        r"|跨\s*(?:好?幾|多|數)?(?:次|個)?\s*(?:工作階段|sessions?\b|對話|天|週|月)|分(?:很多|好幾|多|幾)次"
        r"|(?:一次|一天)(?:對話)?(?:做|弄)不完|(?:好幾|數|多|幾)個\s*(?:sprint|月|禮拜|星期|季)|新\s*session"
    ),
    "milestone": (
        r"\bmilestones?\b|\btarget\s+dates\b|\bexit\s+criteria\b"
        r"|\b(?:gate|checkpoint|sign-?off)s?\s+(?:at|after|for|between)\s+(?:the\s+end\s+of\s+)?(?:each|every)\b"
        r"|里程碑|檢核點|檢查點|階段性(?:目標|驗收|成果)|每(?:個|一)?階段"
    ),
    "dependency-dag": (
        r"\bdependency[-\s]?(?:dag|graph|map|order|chain)s?\b"
        r"|\border(?:ed|ing)?\b(?:\s+\w+){0,3}\s+by\s+dependenc(?:y|ies)\b"
        r"|\b(?:dependency|import|topological|build)\s+order\b"
        r"|\b(?:depends?|depending|blocks?|blocked|blocking|waits?|waiting)\s+(?:on|by)?\s*(?:each\s+other|one\s+another|the\s+previous|earlier)\b"
        r"|\bprerequisites?\b"
        r"|(?:相依|依賴)(?:性)?(?:圖|工作|dag|關係|順序)|互相\s*(?:block|卡|依賴|相依|等)|卡住誰|先後(?:順序|關係)"
        r"|等[^,;。，；]{1,14}(?:完|好|後|過)[^,;。，；]{0,4}才(?:能|可以)|沒[^,;。，；]{1,14}前[^,;。，；]{0,12}(?:不能|無法|不可)"
        r"|前置(?:作業|任務|條件|工作)"
    ),
}
# 逐一點名兩個以上的儲存庫，也是跨儲存庫工作。
NAMED_REPOSITORY = r"\b([a-z][a-z0-9-]*)\s+repos?\b"
NAMED_REPOSITORY_FILLERS = frozenset("a an each every her his its my one our per that the their this your".split())
STRUCTURAL_NEGATION = (
    r"(?:\b(?:no|not|don't|doesn't|dont|doesnt|isn't|aren't|without|never|skip|nor)\b(?!.*\b(?:but|just|only)\b)"
    r"|不要|不用|不必|不需要?|無須|無需|沒有|並非|不是|先別|勿)[^,.;。，；]*$"
)
