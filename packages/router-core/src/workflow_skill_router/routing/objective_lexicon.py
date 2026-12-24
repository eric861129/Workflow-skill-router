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
        architect brainstorm design outline plan propose prototype redesign scope sketch wireframe
    """,
    IMPLEMENT: """
        apply automate bootstrap build bump cache change clean code configure consolidate
        convert debug delete deprecate develop disable drop enable encrypt expose extract fix
        harden implement improve install instrument integrate introduce localize merge migrate
        modernize move optimise optimize patch port provision rebuild reduce refactor remediate
        remove rename repair replace resolve restructure retrain retire revamp rework scaffold
        schedule setup simplify split standardize swap train translate tune unify upgrade wire
    """,
    TEST: "bench-test cover load-test pin smoke-test stress-test test validate verify",
    DOCUMENT: "document",
    RELEASE: "deploy launch publish release ship",
})

# 同時常當名詞的動詞；只有落在動詞位置才算動作。
ENGLISH_NOUN_VERBS = frozenset("""
    audit benchmark build cache change code debug deploy design document extract fix launch merge patch
    plan port profile prototype release research review rework schedule scope setup sketch
    spike split study survey swap test train upgrade wireframe
""".split())

ENGLISH_NOUN_MODIFIERS = ENGLISH_NOUN_VERBS | frozenset("ci e2e integration lint staging unit".split())

# 階段由受詞決定的動詞：write tests 是測試，write a runbook 是文件。
# 值為受詞不是已知產物時的預設家族；None 表示不算階段。
ENGLISH_GENERIC_VERBS: dict[str, str | None] = {
    "add": IMPLEMENT, "create": IMPLEMENT, "make": IMPLEMENT, "update": IMPLEMENT,
    "write": IMPLEMENT, "cut": IMPLEMENT, "generate": IMPLEMENT, "extend": IMPLEMENT,
    "rewrite": IMPLEMENT, "draft": DOCUMENT, "deliver": None, "do": None, "give": None,
    "hand": None, "include": None, "need": None, "needs": None, "perform": None,
    "prepare": None, "produce": None, "provide": None, "put": None, "run": None,
    "set": None, "want": None,
}

ENGLISH_ARTIFACTS = _index({
    ANALYZE: "analysis audit benchmark investigation review",
    PLAN: """
        design designs mockup mockups plan prd proposal prototype requirements rfc roadmap
        spec specification specs strategy wireframe wireframes
    """,
    IMPLEMENT: "code implementation",
    TEST: "coverage e2e pass suite test testing tests",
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
    ("dig", ("through",), ANALYZE),
    ("track", ("down",), ANALYZE),
    ("set", ("up",), IMPLEMENT),
    ("stand", ("up",), IMPLEMENT),
    ("hook", ("up",), IMPLEMENT),
    ("put", ("in", "place"), IMPLEMENT),
    ("get", ("onto",), IMPLEMENT),
    ("turn", ("into", "a", "prd"), PLAN),
    ("turn", ("into", "a", "spec"), PLAN),
    ("mock", ("up",), PLAN),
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

# 接在另一個動作之後、帶出下一項交付的片語；後面的名詞就是新的階段。
ENGLISH_DELIVERABLE_JOINERS = (
    ("followed", "by"), ("follow", "that", "with"), ("follow", "up", "with"),
    ("after", "that", "the"), ("along", "with"), ("as", "well", "as"), ("plus",),
)

# 緊接在動詞前、仍讓它保持祈使語氣的字。
ENGLISH_LEAD_WORDS = frozenset("""
    & + also actually afterwards and but finally first fully i just kindly lastly later let's
    lets maybe merged next now or please pls plus properly quickly second then third we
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
    r"\b(?:then|after\s+(?:that|which)|afterwards|finally|lastly|follow(?:ed)?\s+(?:by|that|up)|subsequently"
    r"|once\s+(?:that|it|this|everything|done|finished|complete)|when\s+(?:done|finished))\b"
    r"|(?:^|[,.;:!?\n]\s*|\band\s+)next\b(?=\s*,|\s+(?!\S+\s*$)[a-z])"
)
CHINESE_SEQUENCE = r"先|再|接著|然後|最後|隨後|接下來|下一步|(?:之|完成?|好)後"

# --- 繁體中文 -----------------------------------------------------------------

# 不論出現在子句何處都是動作（例如「把 A 換成 B」）。
CHINESE_VERBS = {
    ANALYZE: r"盤點|釐清|調查|排查|追查|摸清|診斷|稽核|健檢|檢討|評估|審查|重現|查出|查明|查清楚|查一下|找出(?=.{0,8}(?:原因|問題|瓶頸))|找到原因|看數據|檢查(?=.{0,12}問題)|做.{0,8}研究",
    PLAN: r"擬定|草擬|構思|整理成(?:需求)?規格|重新設計",
    IMPLEMENT: (
        r"實作|修復|修掉|修好|修完|修正|改成|改用|改寫|改掉|改完|重構|重寫|搬到|搬去|搬完|遷移|遷到"
        r"|轉成|轉換|升級|替換|換成|換掉|換到|新增|加上|加入|建立|建置|架設|做出|做完|做成|做好|做一個"
        r"|串接|優化|移除|刪掉|刪除|調整|加密|合併|抽成|抽到|抽出|導入|補完|補齊|拆成|拆開|拆掉|切版|套用|改善"
        r"|串好|串起來|搭起來|刻出來|刻頁面|埋(?=.{0,6}(?:追蹤|事件|點))|訓練|搬過來|做起來|鎖住"
    ),
    TEST: r"壓測|實測|用(?:單元|整合|端對端)?測試",
    DOCUMENT: r"文件化",
    RELEASE: r"上架(?!時間|日期|狀態|商品)|發版|發一版|發個版|推上(?:正式|線)|推到(?:正式|production|prod)",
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
    r"|附上|更新|製作|列出|提出|出(?=.{0,3}(?:線稿|設計稿|草圖|規格|原型|報告))|畫(?!面|素|質)|加上|新增|建立|做"
)
CHINESE_GENERIC_DEFAULT = {
    "撰寫": IMPLEMENT, "寫": IMPLEMENT, "更新": IMPLEMENT, "製作": IMPLEMENT, "產生": IMPLEMENT,
}


def _english_artifact_words(family: str) -> str:
    words = sorted((word for word, owner in ENGLISH_ARTIFACTS.items() if owner == family), key=len)
    return "|".join(reversed(words))


CHINESE_ARTIFACTS = {
    PLAN: rf"設計(?!文件|系統)|規格|原型|企劃|方案|線稿|草圖|規劃|\b(?:{_english_artifact_words(PLAN)})\b",
    TEST: rf"測試(?!機|環境|帳號|資料|報告|案例|補)|\b(?:{_english_artifact_words(TEST)})\b",
    DOCUMENT: rf"文件|手冊|指南|說明|報告|教學|筆記|文案|\b(?:{_english_artifact_words(DOCUMENT)})\b",
    RELEASE: r"上線",
}
# 「介面設計、前端實作，還有端對端測試」：沒有動詞的交付項目清單，看每一項的結尾。
CHINESE_LIST_SEPARATOR = r"[,、;。]|還有|以及|跟|和|與"
CHINESE_LIST_ITEMS = {
    PLAN: r"(?:設計|設計稿|規格|線稿|原型)$",
    IMPLEMENT: r"(?:實作|開發|切版|清洗|工程|訓練|重構)$",
    TEST: r"測試$",
    DOCUMENT: r"(?:文件|手冊|說明)$",
    RELEASE: r"(?:部署|上線)$",
}
CHINESE_PROCESS_NOTES = r"流程$"
CHINESE_NEGATION = (
    r"(?:不要|不用|不必|不需要?|不得|無須|無需|沒有|先別|別|勿|不)(?:再|先|去|幫我|急著|另外)?\s*$"
)
CHINESE_COORDINATED_NEGATION = r"(?:不要|不用|不必|不需要|無須|無需|不|別|勿)[^,;。，；]{0,16}(?:或|和|及|與|跟)\s*$"

# --- 長期工作的結構訊號 -------------------------------------------------------

_COUNT = (
    r"(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?<!\d)\d{1,4}|several|multiple|many"
    r"|all(?:\s+of)?|both|every|each|separate|different|various)"
)
_REPO = r"(?:repos?|repositor(?:y|ies)|codebases?)"
_SYSTEMS = r"(?:services|microservices|apps|applications|backends|frontends|clients|sites|products|projects|packages|tools|teams)"
# 數量詞都有長度上限，避免超長數字造成 regex 回溯。
_ZH_NUMBER = r"(?:(?<!\d)\d{1,4}|[兩二三四五六七八九十百]{1,4})"
_ZH_COUNT = rf"(?:{_ZH_NUMBER}幾?|好幾|多|幾|數|各|每|所有|全部|不同|獨立的)"
_ZH_REPO = r"(?:repos?\b|repository|repositories|codebases?|儲存庫|倉庫|程式碼?庫|原始碼|專案)"
_ZH_SYSTEM = r"(?:微?服務|services?\b|子?系統|產品線|產品|內部工具|團隊|站台)"
_STAGE = (
    r"(?:stages?|steps?|stops?|phases?|sprints?|increments?|tranches?|tiers?|waves?|batch(?:es)?"
    r"|boundar(?:y|ies)|releases?|regions?|modules?|domains?|areas?)"
)
_ZH_STAGE = r"(?:階段|波|批|期|梯次|關|節點|季|週|個月|個模組|區塊|塊|廠區?|輪)"
_SPAN = r"(?:days|weeks|months|quarters|sprints|years|evenings|weekends|sittings|sessions|conversations)"

# 每一類都描述「結構」，單一訊號不會升級；至少兩類同時成立才算長期工作。
STRUCTURAL_SIGNALS = {
    # 範圍橫跨多個儲存庫、服務或產品。
    "cross-repo": (
        rf"\b(?:cross|multi)[-\s]?{_REPO}\b"
        rf"|\b{_COUNT}\s+(?:[a-z-]+\s+){{0,3}}(?:{_REPO}|{_SYSTEMS})\b"
        rf"|\b(?:per|across|over)\s+(?:[a-z-]+\s+){{0,2}}{_REPO}\b|\b(?:its|their)\s+own\s+{_REPO}\b"
        rf"|(?<![a-z0-9-])(?:[a-z0-9-]+(?:\s+[a-z0-9-]+)?,\s+){{1,5}}(?:[a-z0-9-]+\s+){{1,3}}?and\s+(?:the\s+)?(?:[a-z0-9-]+\s+){{1,2}}(?:{_REPO}|{_SYSTEMS})\b"
        r"|\bevery\s+service\b|\bservice\s+by\s+service\b|\beverywhere\s+we\b|\bsource\s+control\b"
        rf"|跨\s*(?:{_ZH_REPO}|{_ZH_SYSTEM})"
        rf"|{_ZH_COUNT}\s*(?:個|支|份|套|條|種)?\s*[^,;。，；、]{{0,8}}?(?:{_ZH_REPO}|{_ZH_SYSTEM})"
        rf"|(?:分屬|散在|散落|各有|各自)[^,;。，；]{{0,6}}{_ZH_REPO}|公司[^,;。，；]{{0,4}}{_ZH_NUMBER}(?:個|套|條)"
    ),
    # 工期超過一次工作階段，或要求可以中斷後接續。
    "resumable": (
        r"\bresumable\b|\blong[-\s](?:running|term|haul)\b|(?<!\bthe )(?<!\ba )(?<!\bmy )\bresume\b"
        r"|\b(?:pick|picks|picking)\s+(?:\w+\s+){0,2}(?:back\s+)?up\b(?=.{0,16}\b(?:again|later|where|tomorrow|next)\b)"
        r"|\bpick\s+(?:it|this|things)\s+back\s+up\b"
        r"|\b(?:carry|carries|carried|carrying|continue|continues|continuing)\s+(?:on\s+)?(?:from|later|where|next|tomorrow|whenever)\b"
        r"|\bleft\s+off\b|\bwhere\s+(?:you|we|i)\s+(?:stopped|left)\b|\b(?:next|later|tomorrow's|any)\s+(?:later\s+)?session\b|\bfresh\s+context\b"
        r"|\b(?:come|coming|came)\s+back\s+to\s+(?:it|this)\b|\bin\s+and\s+out\s+of\b|\bweek\s+after\s+week\b|\bspare\s+(?:hours|time)\b"
        rf"|(?<!last )(?<!past )(?<!previous )\b(?:several|many|multiple|few|couple\s+of|next|coming|following|between|across|two|three|four|six|eight|(?<!\d)\d{1,4})\s+(?:[a-z]+\s+){{0,2}}{_SPAN}\b"
        rf"|\b(?:for|over)\s+(?:weeks|months|years|quarters)\b|\b(?:next|this)\s+(?:year|quarter)\b|\binto\s+(?:next|the\s+new|spring|summer|autumn|fall|winter)\b"
        r"|\b(?:multi|quarter|months?|year)[-\s](?:day|week|month|quarter|session|long)\b|\bas\s+many\s+sessions\b"
        r"|\b(?:track|save|saves|saving|record|records|keep|persist|logging)\s+(?:the\s+|our\s+|its\s+|a\s+)?(?:progress|state)\b"
        r"|\bsurviv\w+\s+restarts?\b|\boutlive\b|\b(?:don't|never|without|not)\s+los(?:e|ing)\s+(?:your|its|the)\s+place\b|\bleave\s+yourself\s+notes\b|\bledger\b|\btracked\s+backlog\b|\bcarries\s+over\b"
        r"|可續|續作|續做|續跑|接續|銜接|接手|接著做|接回來|繼續做|回來繼續|隔天回來|隨時(?:可能|會|能)?(?:停|中斷)|可暫停|可恢復|中斷(?:後|之後|的地方)"
        r"|持續(?!整合|部署|交付|集成)|(?:保留|保存|記錄|追蹤|記住)(?:目前)?(?:的)?進度|進度(?:記|存)|做到哪|恢復(?:工作|任務|進度)|追蹤清單"
        r"|跨\s*(?:好?幾|多|數)?(?:次|個)?\s*(?:工作階段|sessions?\b|對話|天|週|月|季)|分(?:很多|好幾|多|幾)(?:次|天)|不同天"
        r"|(?:一次|一天)(?:對話)?(?:做|弄)不完|(?:新|換)[^,;。，；]{0,5}(?:session|對話|工作視窗)|長期|長程|馬拉松|好一陣子|慢慢(?:推|做|補)"
        rf"|(?<!最近)(?<!過去)(?<!前)(?:半年|一整年|(?:好?幾|數|多|{_ZH_NUMBER})\s*個?\s*(?:sprints?\b|月|季|週|禮拜|星期))(?!的?(?:資料|紀錄|報表|訂單|數據))"
        r"|(?:到|拖到|做到|從現在到|預計)[^,;。，；]{0,4}(?:年底|明年|下一?個?(?:季|quarter|月)|春天|夏天|秋天|冬天)|每個?(?:週末|晚上|週|禮拜)|逐季"
    ),
    # 分段推進，而且每段有明確的通過條件。
    "milestone": (
        r"\bmilestones?\b|\btarget\s+dates\b|\bexit\s+criteria\b|\bdefinition\s+of\s+done\b|\bgo/no-go\b|\bcheckpoints?\b|\bgated\s+(?:on|by)\b"
        rf"|\b(?:each|every)\s+{_STAGE}\b|\b{_STAGE}\s+(?:to|by)\s+{_STAGE}\b|\bin\s+(?:[a-z]+\s+){{0,2}}(?:stages|phases|increments|tranches|waves|batches|releases)\b"
        r"|\b(?:sign|signs|signed|signing)[-\s]?off\b|\bto\s+sign\b|\bacceptance\s+(?:tests?|evidence|criteria)\b|\bonly\s+advance\b|\bapproval\s+at\b"
        r"|\balpha,?\s+(?:and\s+)?beta\b|\bbeta,\s+rc\b|\bm1\b.{0,8}\bm2\b|\bevt\b|\bfull\s+cutover\b|\bsoak\s+period\b|\bepic\b"
        rf"|里程碑|檢核點|幾個關卡|沒達標|各自?有[^,;。，；]{{0,4}}(?:條件|標準)|留下佐證|檢查點|交付點|准出|階段性(?:目標|驗收|成果)|每\s*(?:一|個|兩|完成一)?個?\s*{_ZH_STAGE}[^,;。，；]{{0,12}}(?:驗收|目標|交付|通過|過|簽|確認|點頭|標準|條件|結束|達|里程)"
        rf"|(?:分|設)(?:成|了|為)?\s*{_ZH_NUMBER}?(?:幾|多)?個?\s*{_ZH_STAGE}|分(?:階段|期|批|波|梯次|段)|逐(?:批|段|系統|步)(?:完成|簽|驗收|推)|(?:驗收|簽核|點頭|通過|過\s*gate|達標|確認了?|穩了?)[^,;。，；]{{0,3}}才"
        r"|\bepic\b|史詩|等我(?:說可以|確認|點頭)"
    ),
    # 工作項目彼此有先後或阻擋關係。
    "dependency-dag": (
        r"\bdependency[-\s]?(?:dag|graph|map|order|chain)s?\b|\bdag\b|\bprerequisites?\b|\bpredecessors?\b|\bblockers\b"
        r"|\border(?:ed|ing)?\b(?:\s+\w+){0,3}\s+by\s+dependenc(?:y|ies)\b"
        r"|\b(?:dependency|import|topological|build|upstream|downstream)(?:/\w+)?\s+order\b"
        r"|\b(?:block|blocks|blocked|blocking)\s+(?:by|on|each\s+other|one\s+another|which|the\s+(?:next|others?|rest))\b|\bones?\s+block\b"
        r"|\b(?:depends|depending|relies|relying|rely)\s+on\b|\b(?:wait|waits|waiting)\s+(?:on|for)\s+(?:each|it|the\s+(?:one|others?|previous|first|rest)|one)\b"
        r"|\b(?:can't|cannot|can\s+not|nothing|none|don't|shouldn't)\b[^.;,]{0,40}\b(?:until|before)\b|\bonly\s+after\b|\bunlocked\s+by\b|\bgoes\s+first\b|\bbefore\s+(?:any\s+of|the\s+(?:next|ones|others|apps|consumers))\b|\bahead\s+of\s+the\b|\bhas\s+to\s+land\b"
        r"|(?:相依|依賴)(?:性)?(?:圖|工作|dag|關係|順序|\b|$)|(?:前後|互相|彼此|之間)[^,;。，；]{0,4}(?:block|卡|依賴|相依|等|牽制|阻擋)|阻擋關係|會\s*block|blocked\s+by|dependency\s*也?要"
        r"|卡住誰|誰(?:要)?等誰|先後(?:順序|關係)|照[^,;。，；]{0,5}順序|依序(?:推|完成)|前置(?:作業|任務|條件|工作)|才解鎖|排最後"
        r"|等[^,;。，；]{1,14}(?:完|好|後|過)[^,;。，；]{0,4}才(?:能|可以)|(?:沒|未)[^,;。，；]{1,14}前?[^,;。，；]{0,12}(?:不能|無法|不可|先不|就不)"
        r"|(?:穩|定案|完成|確認)[^,;。，；]{0,3}[,，]?[^,;。，；]{0,8}才(?:能|可以|換|動|開|切|跟|往|繼續|放行)|得等|才能跟進|靠前一"
    ),
}
# 修正、解釋、查詢或小幅調整既有功能。這類句子常會描述系統本身的階段、相依或工期，
# 那是「被處理的東西」的結構，不是工作本身的結構。
LOCAL_CHANGE_HEAD = (
    r"(?:^|[,.;:!?]\s*)(?:please\s+|can\s+you\s+|could\s+you\s+|help\s+me\s+|kindly\s+)*"
    r"(?:fix|debug|diagnose|explain|describe|document|show|display|draw|list|rename|add|adjust|speed\s+up"
    r"|find\s+out|figure\s+out|make\s+the|make\s+sure|write\s+an?\s+(?:\w+\s+)?(?:query|function|script|regex|test|helper|hook|component))\b"
    r"|(?:^|[.!?]\s+)(?:why|how|what|which|where)\b"
    r"|(?:^|[,;。，；:：])\s*(?:請|幫我|麻煩|協助|幫忙|你)*\s*"
    r"(?:修(?:正|好|復|掉|一下)|解釋|說明|查(?:一下|詢|出)|找出|為什麼|為何|如何|怎麼|畫|列出|匯出|加快|新增|加上|加入|加個|調整|顯示|讓|把[^,;。，；]{1,20}(?:改成|改為|調整))"
)
# 補述既有系統的子句。局部工作只看去掉這些子句之後剩下的內容。
DESCRIBED_SYSTEM = (
    r"\b(?:when|that|which|where|so|why|because|whose|if|how|after|before|until|while|once|what)\b[^,.;!?]*"
    r"|(?:為什麼|為何|如何|怎麼)[^,;。，；!?]*|[^,;。，；!?]*的|只[^,;。，；!?]*|[^,;。，；!?]*(?:不能|無法|失敗)[^,;。，；!?]*"
)

# 逐一點名兩個以上的儲存庫，也是跨儲存庫工作。
NAMED_REPOSITORY = r"\b([a-z][a-z0-9-]*)\s+repos?\b"
NAMED_REPOSITORY_FILLERS = frozenset("a an each every her his its my one our per that the their this your".split())
STRUCTURAL_NEGATION = (
    r"(?:\b(?:no|not|don't|doesn't|dont|doesnt|isn't|aren't|without|never|skip|nor)\b(?!.*\b(?:but|just|only)\b)"
    r"|不要|不用|不必|不需要?|無須|無需|沒有|並非|不是|先別|勿)[^,.;。，；]*$"
)
