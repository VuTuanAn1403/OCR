"""Auditable lower-bound evidence rules; quantification must belong to this indicator."""

import re

from ..contracts import NOISE, norm

TOPICS = {
    "CX1": r"kênh (?:số|bán hàng|giao dịch)|bán hàng (?:online|trực tuyến)|thương mại điện tử|mobile app|ứng dụng di động|giao dịch (?:số|trực tuyến)|ngân hàng số|digital banking|e-commerce|mobile banking|thanh toán (?:nfc|di động)|internet banking",
    "CX2": r"cá nhân hóa|cá nhân hoá|gợi ý sản phẩm|chân dung khách hàng|customer 360|ưu đãi riêng",
    "CX3": r"đa kênh|omni.?channel|chatbot|voicebot|contact center|tổng đài thông minh|trợ lý ảo",
    "ST1": r"chuyển đổi số|chiến lược số|doanh nghiệp số|lộ trình số|tầm nhìn số",
    "ST2": r"dự án số|chuyển đổi số|công nghệ thông tin|cntt|hạ tầng số|hệ thống số|phần mềm|erp|dự án công nghệ",
    "ST3": r"mô hình kinh doanh số|hệ sinh thái số|mô hình kinh doanh.{0,35}(?:số|công nghệ)|dịch vụ số|open banking|dịch vụ fintech|nền tảng kinh doanh số",
    "IN1": r"điện toán đám mây|cloud|hạ tầng mạng|trung tâm dữ liệu|data cent(?:er|re)|ảo hóa|kubernetes",
    "IN2": r"\berp\b|\bcrm\b|\bsap\b|core banking|quản trị lõi|phần mềm quản trị|quản lý quan hệ khách hàng|hoạch định nguồn lực doanh nghiệp",
    "IN3": r"an (?:toàn thông tin|ninh mạng)|bảo mật mạng|iso(?:/iec)? 27001|pci dss|trung tâm.{0,16}an ninh|zero trust|tấn công mạng",
    "OP1": r"văn phòng (?:điện tử|không giấy)|e-office|ký số|hóa đơn điện tử|quản lý văn bản điện tử|phê duyệt trực tuyến|số hóa quy trình|quy trình số|luồng công việc số",
    "OP2": r"tự động hóa|tự động hoá|\brpa\b|\biot\b|\bscada\b|internet vạn vật|nhà máy thông minh|robot phần mềm",
    "OP3": r"quản trị rủi ro số|chuỗi cung ứng số|\b(?:scm|wms|tms)\b|hệ thống cảnh báo sớm|truy xuất nguồn gốc|quản lý kho thông minh|kiểm soát rủi ro tự động",
    "CU1": r"(?:ban chỉ đạo|ủy ban|uỷ ban|khối|giám đốc|trung tâm|bộ phận|phụ trách|đầu mối).{0,18}chuyển đổi số",
    "CU2": r"kỹ năng số|văn hóa số|sáng kiến số|năng lực số|(?:đào tạo|tập huấn).{0,32}(?:chuyển đổi số|công nghệ|cntt|dữ liệu|trí tuệ nhân tạo|an ninh mạng|kỹ năng số)",
    "CU3": r"môi trường làm việc số|digital workplace|cộng tác trực tuyến|quản trị nhân sự số|hrms|hr portal|giao việc trực tuyến|(?:nền tảng|ứng dụng).{0,15}làm việc từ xa",
    "DA1": r"kho dữ liệu|data warehouse|data lake|\bedw\b|hồ dữ liệu|hợp nhất dữ liệu|cơ sở dữ liệu tập trung|tích hợp dữ liệu",
    "DA2": r"quản trị dữ liệu|data governance|làm sạch dữ liệu|chuẩn hóa dữ liệu|dữ liệu chủ|master data|data quality|chất lượng dữ liệu|quản lý dữ liệu chủ",
    "DA3": r"trí tuệ nhân tạo|học máy|machine learning|big data|dữ liệu lớn|phân tích dữ liệu|genai|power ?bi|business intelligence|\b(?:ai|bi)\b|ra quyết định dựa trên dữ liệu",
}
TOPICS = {k: re.compile(r"(?<!\w)(?:" + v + r")(?!\w)") for k, v in TOPICS.items()}
METRICS = dict(
    CX1="khách hàng|người dùng|giao dịch|doanh thu|đơn hàng",
    CX2="chuyển đổi|chiến dịch|csat|nps|hài lòng",
    CX3="yêu cầu|lượt|tương tác|xử lý|hài lòng",
    ST1="kpi|chỉ tiêu|mục tiêu",
    ST3="doanh thu|tăng trưởng|đối tác",
    IN1="uptime|tải|rack|máy chủ|dung lượng",
    IN2="chi nhánh|đơn vị|nhà máy|công ty|cửa hàng|giao dịch|kết nối",
    IN3="sự cố|bảo vệ|hệ thống|tấn công",
    OP1="quy trình|văn bản|hóa đơn|tiết kiệm|ký số",
    OP2="quy trình|tự động hóa|năng suất|dây chuyền",
    OP3="tồn kho|giao hàng|rủi ro|thời gian|cảnh báo",
    CU1="nhân viên|kỹ sư|nhân sự|chuyên viên",
    CU2="lượt|người|giờ|sáng kiến|nhân viên|học viên",
    CU3="sử dụng|tài khoản|nhân viên|người dùng",
    DA1="tb|gb|bản ghi|nguồn|dung lượng",
    DA2="hồ sơ|chính xác|làm sạch|xác thực",
    DA3="mô hình|độ chính xác|dự báo|tiết kiệm|doanh thu",
)
EXCLUDE = re.compile("|".join(NOISE))
NEG = re.compile(
    r"(?:chưa|không|ngừng|tạm dừng|hủy bỏ|dừng|không còn)\s+(?:được |từng |còn |thực hiện )?(?:triển khai|áp dụng|sử dụng|vận hành|đưa vào|có|thực hiện|thành lập|tiếp tục|hoạt động|ứng dụng|xây dựng|đầu tư)"
)
FUTURE = re.compile(
    r"\b(?:dự kiến|kế hoạch|dự toán|sẽ|khảo sát|dự định|hướng tới|đề xuất|mục tiêu|dự thảo|định hướng|thử nghiệm|nghiên cứu|dự trù|chuẩn bị|phấn đấu)\b"
)
ACTIVE = re.compile(
    r"đã (?:hoàn thành|xây dựng|áp dụng|đưa|sử dụng|ra mắt|ban hành|ứng dụng|triển khai|tổ chức|thành lập|đầu tư|chuyển|cung cấp|thực hiện|tích hợp|khai thác)|vận hành|đang (?:sử dụng|áp dụng|khai thác|hoạt động)|đi vào hoạt động|đưa vào sử dụng|được triển khai|đang chạy|đã chạy|chính thức (?:sử dụng|ra mắt)|đã được (?:áp dụng|triển khai|đưa|sử dụng|thành lập|ban hành)"
)
TECH = re.compile(
    r"hệ thống|công nghệ|ứng dụng|phần mềm|mô hình|giải pháp|nền tảng|thuật toán|dữ liệu|phân tích|tự động|trí tuệ|robot|triển khai|vận hành|giải ngân|dự án"
)
AMOUNT = re.compile(
    r"(?<!\d)\d[\d., ]{0,48}(?:tỷ|tỉ|triệu|nghìn|đồng|vnd|usd|%\s*(?:doanh thu|capex|ngân sách))"
)
OTHER = re.compile(
    r"(?:đối tác|khách hàng|đối thủ|nhà cung cấp|các doanh nghiệp|nhiều ngân hàng|thị trường)(?: của (?:công ty|chúng tôi))?\s+(?:đã|đang|dự kiến|sẽ|có kế hoạch|triển khai|sử dụng)"
)
APPROVE = re.compile(
    "đã (?:được )?(?:duyệt|phê duyệt|thông qua|phê chuẩn)|được (?:duyệt|phê duyệt|thông qua)|phê duyệt chính thức"
)
PAY = re.compile(
    r"(?:đã|đang|bắt đầu|triển khai|thực hiện) (?:được )?(?:giải ngân|chi\b|thanh toán)|thực chi|giải ngân được"
)


def _project_funding(text):
    """Keep shared project clauses but exclude amounts tied to another object."""
    parts = []
    for clause in re.split(r",\s+|\s+(?:và|nhưng|còn|trong khi|đồng thời)\s+", text):
        payment = PAY.search(clause)
        if payment:
            # An explicit beneficiary overrides the preceding project topic.
            target = re.search(
                r"\b(?:cho|để|vào|phục vụ)\s+(?!(?:năm|quý|tháng|ngày|đầu|giữa|cuối|kỳ|\d{4})\b)(.+)",
                clause[payment.end() :],
            )
            if target and not _project_reference(target[1]):
                clause = clause[: payment.start()]
        if not _project_reference(clause) and re.search(
            r"\b(?:doanh thu|lợi nhuận|tổng tài sản|chi phí|giá vốn)\b", clause
        ):
            # A share of revenue is an allowed measure, unlike a revenue figure.
            if not re.search(r"%\s*doanh thu", clause):
                continue
        parts.append(clause)
    return " ".join(parts).strip()


def _project_reference(text):
    return TOPICS["ST2"].search(text) or re.search(
        r"\b(?:dự án|hệ thống|hạng mục|chương trình|danh mục) (?:này|trên|đó|nêu trên)\b", text
    )


def level(code, text, year):
    t = norm(text)
    if EXCLUDE.search(t) or OTHER.search(t):
        return None
    if re.search(
        r"khấu hao|hao mòn|nguyên giá|vốn hóa và hạch toán|tài sản cố định vô hình", t
    ) and not re.search("phê duyệt|giải ngân|dự án", t):
        return None
    if code == "ST2":
        # Never borrow a payment or amount from a separate financial statement.
        clauses = re.split(
            r"[!?;]+|\.(?!\d)|,\s*(?=(?:doanh thu|lợi nhuận|tổng tài sản)\b)",
            t,
        )
        if len(clauses) > 1:
            matches = (level(code, clause, year) for clause in clauses if clause.strip())
            return max(filter(None, matches), key=lambda match: match[0], default=None)
        t = _project_funding(t)
    topic = TOPICS[code].search(t)
    if not topic or re.match(r"\s*[:#]?\s*\d{5,}", t[topic.end() :]):
        return None
    if topic.group() in (
        "ai",
        "bi",
        "erp",
        "crm",
        "rpa",
        "iot",
        "sap",
        "tms",
        "wms",
        "scm",
    ) and not TECH.search(t):
        return None
    if (
        code == "DA3"
        and topic.group() == "ai"
        and re.search(r"\bai (?:cũng|đó|là|có|sẽ|được|đang|đã)\b", t)
        and "AI" not in text
    ):
        return None
    years = {int(y) for y in re.findall(r"\b(?:19|20)\d{2}\b", t)}
    if years and max(years) < year and not re.search(r"\b(?:hiện nay|tiếp tục|đến nay|trong năm)\b", t):
        return None
    future = bool(FUTURE.search(t)) or (year not in years and any(y > year for y in years))
    neg = bool(NEG.search(t))
    approved = bool(APPROVE.search(t)) and not re.search(
        r"(?:chưa|không) (?:được )?(?:duyệt|phê duyệt|thông qua)", t
    )
    if code == "ST2":
        t = re.sub(r"\b(?:nhà|bất động sản|chủ) đầu tư\b", "", t)
        if re.search(r"phần mềm máy (?:vi )?tính|quyền sử dụng đất", t) and not re.search(
            "giải ngân|dự án|ngân sách", t
        ):
            return None
        if not re.search(
            "vốn|kinh phí|đầu tư|ngân sách|giải ngân|dự toán|phân bổ nguồn lực|đã chi|thực chi", t
        ) and not (approved and "dự án" in t):
            return None
        if "công ty cổ phần đầu tư" in t and not re.search("ngân sách|kinh phí|giải ngân|thực chi", t):
            return None
        planned = bool(re.search(r"\b(?:dự toán|dự kiến|đề xuất|dự trù|sẽ|dự định)\b", t)) or (
            years and year not in years
        )
        unpaid = bool(
            re.search(
                r"(?:không|chưa) (?:được |thực hiện |triển khai |thực |có |bắt đầu |tiến hành )*(?:chi\b|giải ngân|thanh toán)",
                t,
            )
        )
        pay = bool(PAY.search(t)) and not unpaid and not planned
        if (
            (pay or approved)
            and AMOUNT.search(t)
            and not planned
            and (years == {year} or ("trong năm" in t and not years))
        ):
            return 3, "Quy mô vốn được duyệt hoặc thực chi gắn với kỳ và dự án số"
        if pay and approved:
            return 2, "Có phê duyệt và triển khai giải ngân"
        if neg and not approved:
            return -1, "Chưa triển khai"
        return 1, "Chủ trương hoặc danh mục chưa có đủ căn cứ giải ngân"
    if neg:
        return -1, "Có thông tin phủ định hoặc dừng hoạt động"
    metric = bool(
        re.search(r"(?<![\w.])(?!(?:19|20)\d\d\b)\d+(?:[.,]\d+)?\s*(?:%|" + METRICS[code] + r")", t)
        and re.search(METRICS[code], t)
    )
    if code == "ST1":
        if not re.search(
            r"chiến lược|lộ trình|tầm nhìn|định hướng|mục tiêu|chủ trương|kpi|đẩy mạnh|kế hoạch|ưu tiên",
            t,
        ):
            return None
        if metric and re.search("đạt|hoàn thành|kết quả", t) and re.search("kpi|chỉ tiêu", t):
            return 3, "KPI và kết quả chiến lược"
        if approved and "lộ trình" in t and re.search("giai đoạn|mục tiêu|từng năm", t):
            return 2, "Lộ trình được duyệt và có mục tiêu hoặc giai đoạn"
        return 1, "Nêu định hướng chuyển đổi số"
    if future:
        return 1, "Kế hoạch hoặc giai đoạn chuẩn bị"
    if not ACTIVE.search(t):
        return None
    # Keep the proximity check linear even in a long OCR paragraph.
    topics = TOPICS[code].finditer(t)
    current = next(topics, None)
    for action in ACTIVE.finditer(t):
        while current and current.start() <= action.start() - 105:
            current = next(topics, None)
        if current and current.start() < action.start() + 105:
            break
    else:
        return None
    if code == "IN3" and (
        re.search("khuyến nghị|cần phải", t)
        or not re.search(
            r"phần mềm|hệ thống|giải pháp|trung tâm|bảo mật|tiêu chuẩn|iso|pci dss|chứng nhận|tường lửa|zero trust|\bsoc\b",
            t,
        )
    ):
        return None
    if code == "CX3" and not re.search("kết nối|liên thông|đa kênh|omni.?channel", t):
        return None
    if code == "CU1" and not re.search("chuyên trách|ban chỉ đạo|ủy ban|uỷ ban|khối", t):
        return 1, "Có phân công đầu mối"
    if code == "IN2" and not re.search("vận hành|đang chạy|đã chạy|sử dụng|hoạt động|khai thác", t):
        return 1, "Triển khai, cần xác nhận vận hành"
    # Use the quantitative thresholds specific to each rubric. Never raise a
    # score solely because an unrelated number is present in a table row.
    if code == "CX2" and not re.search(r"\b(?:ai|crm)\b|dữ liệu|customer 360|phân tích|học máy", t):
        return None
    thresholds = {
        "CX2": r"\bai\b|dữ liệu lớn|big data|học máy",
        "IN1": r"tier [34]|tier i{3}|tier iv|tiêu chuẩn quốc tế|iso|uptime",
        "IN2": r"đồng bộ|toàn|100%|tất cả",
        "IN3": r"chứng nhận|iso|pci dss|soc 24/7",
        "OP3": r"thời gian thực|real.time",
        "CU1": r"chuyên trách|đội ngũ|nhân sự",
    }
    if metric and len(years) <= 1 and (code not in thresholds or re.search(thresholds[code], t)):
        return 3, "Có triển khai và chỉ số định lượng, cần đối chiếu phạm vi"
    return 2, "Đã triển khai hoặc đưa vào vận hành"


def score(code, text, year):
    # Split sentence boundaries without splitting decimal amounts.
    cases = []
    for sentence in re.split(
        r"(?<=[.!?;])\s+|\n|\s+\|\s+",
        text,
        flags=re.I,
    ):
        # OCR may omit punctuation for an entire paragraph. Preserve the
        # subject, negations and period rather than dropping or slicing it.
        result = level(code, sentence, year)
        if result:
            cases.append(result)
    return cases
