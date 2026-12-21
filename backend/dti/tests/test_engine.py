import pytest
from dti_engine.contracts import IND, MAPPING
from dti_engine.evidence import table_rows
from dti_engine.retrieval import assess
from dti_engine.scoring import level
from dti_engine.weighting import ahp, kendall, make, panel, sensitivity, totals

TOPICS = {
    "CX1": "kênh bán hàng trực tuyến",
    "CX2": "hệ thống CRM cá nhân hóa sản phẩm",
    "CX3": "tổng đài đa kênh kết nối khách hàng",
    "ST1": "lộ trình chuyển đổi số theo từng giai đoạn",
    "ST2": "danh mục dự án số và đang giải ngân",
    "ST3": "mô hình kinh doanh số",
    "IN1": "hạ tầng điện toán đám mây",
    "IN2": "hệ thống ERP",
    "IN3": "giải pháp an ninh mạng",
    "OP1": "văn phòng điện tử",
    "OP2": "hệ thống tự động hóa",
    "OP3": "hệ thống quản trị rủi ro số",
    "CU1": "ban chỉ đạo chuyển đổi số chuyên trách",
    "CU2": "chương trình đào tạo kỹ năng số",
    "CU3": "môi trường làm việc số",
    "DA1": "kho dữ liệu",
    "DA2": "quy trình quản trị dữ liệu",
    "DA3": "hệ thống phân tích dữ liệu",
}


@pytest.mark.parametrize("code", TOPICS)
def test_all_rules(code):
    topic = TOPICS[code]
    verb = {
        "ST1": "đã phê duyệt",
        "ST2": "đã phê duyệt",
        "CU1": "đã thành lập",
        "CU2": "đã tổ chức",
    }.get(code, "đã đưa vào vận hành")
    assert level(code, f"Công ty {verb} {topic}.", 2024)[0] == 2
    assert level(code, f"Đối tác {verb} {topic}.", 2024) is None
    assert level(code, f"Công ty dự kiến triển khai {topic} vào năm 2025.", 2024)[0] <= 1
    assert level(code, f"Công ty chưa triển khai {topic}.", 2024)[0] <= 0


@pytest.mark.parametrize(
    "text,expected",
    [
        ("Công ty đã duyệt danh mục dự án số, chưa giải ngân, chưa nêu số tiền.", 1),
        ("Danh mục dự án số được phê duyệt nhưng chưa triển khai giải ngân.", 1),
        ("Công ty đã phê duyệt danh mục dự án chuyển đổi số nhưng chưa có giải ngân.", 1),
        ("Công ty đã duyệt danh mục dự án số và sẽ giải ngân trong năm 2025.", 1),
        ("Danh mục dự án số được phê duyệt và đã giải ngân.", 2),
        ("Công ty đã phê duyệt và triển khai giải ngân dự án số.", 2),
        ("Công ty đã phê duyệt dự toán 5 tỷ đồng đầu tư CNTT dự kiến năm 2024.", 1),
        ("Năm 2024 đã duyệt dự án số, chưa giải ngân. Doanh thu 5 tỷ đồng.", 1),
        ("Năm 2024 đã duyệt dự án số, doanh thu đạt 5 tỷ đồng.", 1),
        ("Năm 2024 đã duyệt dự án số. Đã giải ngân cho nhà máy.", 1),
        ("Năm 2024 đã duyệt dự án số và đã giải ngân 1.500 triệu đồng.", 3),
        ("Năm 2024 công ty đã duyệt ngân sách 4 tỷ đồng cho dự án số.", 3),
        ("Trong năm công ty đã chi 4% doanh thu đầu tư dự án số.", 3),
        ("Năm 2023 công ty đã giải ngân 3 tỷ đồng dự án số.", None),
        ("Hợp đồng thuê tài chính số 50134 cho dự án số.", None),
        ("Nguyên giá phần mềm và khấu hao trong kỳ", None),
        ("Công ty trao đổi với nhà đầu tư qua hệ thống CNTT", None),
    ],
)
def test_st2(text, expected):
    v = level("ST2", text, 2024)
    assert (v[0] if v else None) == expected


@pytest.mark.parametrize(
    "continuation,expected",
    [
        ("nhưng chưa giải ngân, chi phí xây nhà máy là 5 tỷ đồng", 1),
        ("và đã giải ngân cho nhà máy", 1),
        ("và đã giải ngân 5 tỷ đồng cho nhà máy", 1),
        ("và đã chi 50 triệu đồng để mua xe", 1),
        ("và đã giải ngân cho dự án này", 2),
        ("và đang giải ngân cho hệ thống ERP", 2),
        ("và đã giải ngân 5 tỷ đồng vào tháng 6", 3),
        ("và đã giải ngân 5,5 tỷ đồng cho dự án này", 3),
        ("và đã giải ngân 5 tỷ đồng để triển khai phần mềm", 3),
    ],
)
def test_st2_funding_must_refer_to_the_digital_project(continuation, expected):
    text = f"Năm 2024 công ty đã phê duyệt dự án số {continuation}."
    info = dict(approved=[], keywords=[])
    assert assess([row(1, text)], 2024, info)["ST2"]["score"] == expected


@pytest.mark.parametrize("before", [True, False])
def test_ocr_long_sentence_keeps_st2_evidence(before):
    detail = "chi tiết " * 200
    evidence = "Năm 2024 đã duyệt dự án số và đã giải ngân 5 tỷ đồng"
    text = detail + evidence if before else evidence + " " + detail
    result = assess([row(1, text)], 2024, dict(approved=[], keywords=[]))["ST2"]
    assert result["score"] == 3
    assert result["evidence"][0]["page"] == 1


def row(i, t):
    return dict(page=i, id=str(i), kind="paragraph", raw=t, text=t, review=False, multi=True)


def test_retrieval_without_keyword_hits_and_conflict_before_limit():
    assert set(TOPICS) == set(IND) and len(MAPPING) == 86
    rows = [row(i, f"Công ty vận hành hệ thống ERP cho đơn vị thứ {i}.") for i in range(1, 9)]
    info = dict(approved=[], keywords=[])
    result = assess(rows, 2024, info)
    assert result["IN2"]["score"] == 2 and len(result["IN2"]["evidence"]) == 5
    rows.append(row(9, "Công ty chưa triển khai hệ thống ERP."))
    x = assess(rows, 2024, info)["IN2"]
    assert x["score"] is None and any(a["page"] == 9 for a in x["evidence"])
    assert not any(
        e["score"]
        for e in assess(
            [
                row(48, "Hợp đồng thuê tài chính số 1234"),
                row(49, "Đã tổ chức lớp kỹ năng sống"),
                row(50, "Ai cũng đã làm việc tại đây"),
            ],
            2024,
            info,
        ).values()
    )


@pytest.mark.parametrize(
    "code,text",
    [
        ("IN2", "Đã vận hành hệ thống ERP đồng bộ tại 100% chi nhánh."),
        ("DA3", "Đã vận hành 25 mô hình AI phục vụ phân tích dữ liệu."),
        ("CU2", "Đã tổ chức đào tạo kỹ năng số cho 200 nhân viên."),
        ("ST1", "Chiến lược chuyển đổi số năm 2024 đã đạt 90% KPI."),
    ],
)
def test_quantitative(code, text):
    assert level(code, text, 2024)[0] == 3


@pytest.mark.parametrize(
    "text",
    [
        "Hợp đồng thuê tài chính số C200339102 ngày 17/7/2020",
        "Hợp đồng thuệ tài chính số czoo210302 ngày 14/02/2020",
        "Hợp đồng thuê tài chính số C190201.02 và phụ lục",
    ],
)
def test_lease_identifier_is_not_digital_finance(text):
    info = dict(
        approved=[], keywords=[dict(name="tài chính số", count=1, citations=[dict(page_number=48)])]
    )
    results = assess([row(48, text)], 2020, info)
    assert results["ST3"]["evidence"] == [] and info["keywords"][0]["count"] == 1


def test_independent_table_cells_and_known_unit():
    info = dict(approved=[], keywords=[])
    r = row(48, "Kế hoạch làm việc | Dữ liệu lớn của 8.000 giờ hoạt động")
    assert assess([r], 2024, info)["DA3"]["score"] == 0
    r.update(
        kind="table",
        text="Dự án số | Ngân sách đã duyệt 2024 = 200",
        cells=[dict(header="", raw="Dự án số"), dict(header="Ngân sách đã duyệt 2024", raw="200")],
        unit=dict(text="triệu đồng", inferred=False),
    )
    assert assess([r], 2024, info)["ST2"]["score"] == 3
    r["unit"]["inferred"] = True
    assert assess([r], 2024, info)["ST2"]["score"] != 3
    assert level("IN3", "vận hành sản xuất, an toàn thông tin và môi trường, xã hội", 2024) is None


def test_table_provenance():
    def cell(r, t):
        return dict(
            row=r,
            col=0,
            col_span=1,
            text_raw=t,
            text_corrected=t,
            column_header=(r == 0),
            bbox_source="cell",
            bbox=[0, r * 5, 50, r * 5 + 5],
        )

    _, line = table_rows(
        dict(table_id="t", engine="test", cells=[cell(0, "2024"), cell(1, "100")]), None
    )
    assert line["text"] == "2024 = 100" and line["raw"] == "100"
    assert line["cells"][0]["header_boxes"] == [[0, 0, 50, 5]] and not line["review"]


@pytest.mark.parametrize("value", [0, 2, 3])
def test_full_and_missing(value):
    weights = make()
    assert weights["state"] == "PROVISIONAL" and sum(weights["w"].values()) == pytest.approx(1)
    vals = dict.fromkeys(IND, value)
    v = totals(vals, weights)
    assert v["total"] == pytest.approx(100 * value / 3)
    assert all(x == pytest.approx(v["total"]) for x in v["pillars"].values())
    vals["CU2"] = None
    x = totals(vals, weights)
    assert x["total"] is None and x["pillars"]["CU"] is None and x["valid"] == 17
    with pytest.raises(ValueError):
        totals(dict(vals, CU2=4), weights)


def test_ahp_and_years():
    with pytest.raises(ValueError):
        ahp([[1, 9, 1 / 9], [1 / 9, 1, 9], [9, 1 / 9, 1]], 3)
    with pytest.raises(ValueError):
        ahp([[1, 2, 1], [2, 1, 1], [1, 1, 1]], 3)
    assert kendall([[1, 2, 2], [1, 2, 2]]) == pytest.approx(1)
    assert kendall([[1, 2, 3], [3, 2, 1]]) == 0
    a = dict(company="A", year=2022, values=[1] * 18)
    b = dict(company="B", year=2023, values=[1] * 18)
    with pytest.raises(ValueError):
        panel([a, b])
    c = dict(company="C", year=2023, values=[1] * 17 + [3])
    refs = [a, b, c]
    w = make(refs)
    assert "excluded" in w["years"][2022]
    assert w["e"]["DA3"] == pytest.approx(1)
    assert w["state"] == "FROZEN_PILOT"
    assert w["w"]["DA3"] == pytest.approx(0.5 + 0.5 * w["a"]["DA3"])
    assert next(v for v in sensitivity(refs, w) if v["name"] == "annual · entropy1")["max"] == 0
