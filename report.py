"""Read-only analytics. Filtering demo events keeps manual reviews meaningful."""

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pandas as pd
import streamlit as st

from smartvision.settings import DATA, PORT
from smartvision.store import Store

st.set_page_config(page_title="Thống kê · Smart Vision", page_icon="📊", layout="wide")
st.title("Thống kê cảnh báo")
st.caption("Smart Vision  ·  Dữ liệu cục bộ từ các phiên đã chạy")
controls = st.columns([3, 2, 2, 2])
source = controls[0].selectbox("Nguồn", ["Tất cả", "Video mẫu", "Video tải lên", "Webcam"])
period = controls[1].selectbox("Khoảng thời gian", ["Toàn bộ", "Hôm nay", "7 ngày", "30 ngày"])
controls[2].write("")
controls[2].button("Cập nhật", width="stretch")
controls[3].write("")
controls[3].link_button("Mở giám sát", f"http://127.0.0.1:{PORT}", width="stretch")
db = Store(DATA)
events = pd.DataFrame(db.events(-1))
if not events.empty:
    source_names = {"demo": "Video mẫu", "upload": "Video tải lên", "camera": "Webcam"}
    events["source"] = events.source.map(source_names)
    events["day"] = (
        pd.to_datetime(events.created, utc=True)
        .dt.tz_convert(datetime.now().astimezone().tzinfo)
        .dt.date
    )
    if source != "Tất cả":
        events = events[events.source == source]
    if period != "Toàn bộ":
        days = {"Hôm nay": 1, "7 ngày": 7, "30 ngày": 30}[period]
        start = (pd.Timestamp.now() - pd.Timedelta(days=days - 1)).date()
        events = events[events.day >= start]
if events.empty:
    st.info("Chưa có sự kiện trong khoảng đã chọn. Hãy chạy video mẫu hoặc đổi bộ lọc.")
    st.stop()

n = len(events)
reviewed = int((events.review != "pending").sum())
false = int((events.review == "false").sum())
columns = st.columns(4)
columns[0].metric("Tổng cảnh báo", n)
columns[1].metric("Chờ xem", n - reviewed)
columns[2].metric("Đã xác nhận đúng", reviewed - false)
columns[3].metric("Tỷ lệ báo sai", f"{100 * false / reviewed:.1f}%" if reviewed else "—")
st.caption(
    "Tỷ lệ báo sai được tính trên các cảnh báo đã đánh giá. Chỉ số này không đo số sự kiện bị bỏ sót."
)
if "Video mẫu" in set(events.source):
    st.info("Báo cáo đang bao gồm video mẫu. Lọc theo nguồn để xem dữ liệu của riêng bạn.")
a, b = st.columns(2)
a.subheader("Theo đồ vật")
a.bar_chart(events.groupby("kind").size().rename("Số cảnh báo"), color="#08775C", height=265)
b.subheader("Theo ngày")
b.bar_chart(events.groupby("day").size().rename("Số cảnh báo"), color="#2E7495", height=265)
rows = events[["created", "source", "kind", "method", "seconds", "alone", "review"]].copy()
rows["review"] = rows.review.map({"pending": "Chờ xem", "confirmed": "Đúng", "false": "Báo sai"})
rows.columns = [
    "Thời điểm",
    "Nguồn",
    "Đồ vật",
    "Phương pháp",
    "Giây trong video",
    "Thời gian chờ (s)",
    "Đánh giá",
]
st.dataframe(rows, hide_index=True, width="stretch")
st.download_button(
    "Tải bảng đã lọc", rows.to_csv(index=False).encode("utf-8-sig"), "thong-ke.csv", "text/csv"
)
