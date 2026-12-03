import streamlit as st
from datetime import datetime, timedelta

# 網頁基本設定（支援 iOS 加入主畫面全螢幕模式）
st.set_page_config(
    page_title="AI 智能排程管家",
    page_icon="🎩",
    layout="centered",
    initial_sidebar_state="collapsed"
)


# 1. 物件導向資料模型 (對應講義 Ch.2 OOP)
class StudyTask:
    def __init__(self, name: str, total_hours: float):
        self.name = name
        self.total_mins = int(round(total_hours * 60))
        self.remaining = self.total_mins
        self.part = 1


# 2. 排序演算法：插入排序法 (對應講義 Ch.8.3 Insertion Sort)
def insertion_sort_tasks(tasks: list[StudyTask], order_mode: str) -> list[StudyTask]:
    arr = tasks.copy()
    if order_mode == "none":
        return arr

    for i in range(1, len(arr)):
        key = arr[i]
        j = i - 1
        if order_mode == "asc":
            # 短時間優先
            while j >= 0 and arr[j].total_mins > key.total_mins:
                arr[j + 1] = arr[j]
                j -= 1
        elif order_mode == "desc":
            # 長時間優先
            while j >= 0 and arr[j].total_mins < key.total_mins:
                arr[j + 1] = arr[j]
                j -= 1
        arr[j + 1] = key
    return arr


# 3. 智能管家排程核心
class SmartSchedulerLogic:
    @staticmethod
    def format_time(dt: datetime) -> str:
        return dt.strftime("%H:%M")

    @classmethod
    def generate_schedule(
        cls,
        wake_t,
        sleep_t,
        custom_rest_mins: int,
        exec_mode: str,
        sort_mode: str,
        tasks: list[StudyTask]
    ):
        base_date = datetime(2026, 1, 1)
        wake_dt = base_date.replace(hour=wake_t.hour, minute=wake_t.minute)
        sleep_dt = base_date.replace(hour=sleep_t.hour, minute=sleep_t.minute)

        if sleep_dt <= wake_dt:
            sleep_dt += timedelta(days=1)

        if not tasks:
            return [], "主人，請至少輸入一筆有效的項目與時間喔！"

        # 先依使用者選擇的方式進行插入排序
        tasks = insertion_sort_tasks(tasks, sort_mode)

        # 自動建立三餐時段
        meals = []
        if wake_dt.hour < 10 or (wake_dt.hour == 10 and wake_dt.minute <= 30):
            bf_start = wake_dt + timedelta(minutes=30)
            meals.append({"name": "🍳 早餐時間", "start": bf_start, "end": bf_start + timedelta(minutes=30)})

        lunch_start = base_date.replace(hour=12, minute=0)
        lunch_end = base_date.replace(hour=13, minute=0)
        if lunch_start >= wake_dt and lunch_end <= sleep_dt:
            meals.append({"name": "🍱 午餐與午休", "start": lunch_start, "end": lunch_end})

        dinner_start = base_date.replace(hour=18, minute=0)
        dinner_end = base_date.replace(hour=19, minute=0)
        if dinner_start >= wake_dt and dinner_end <= sleep_dt:
            meals.append({"name": "🍽️ 晚餐時間", "start": dinner_start, "end": dinner_end})

        schedule = []
        curr = wake_dt

        # 起床儀式
        morning_prep_end = min(wake_dt + timedelta(minutes=30), sleep_dt)
        if morning_prep_end > curr:
            schedule.append({
                "time": f"{cls.format_time(curr)} - {cls.format_time(morning_prep_end)}",
                "type": "生活儀式",
                "title": "☀️ 起床洗漱、喝杯溫水喚醒大腦",
                "note": "開啟美好的一天"
            })
            curr = morning_prep_end

        task_idx = 0
        need_rest = False

        while curr < sleep_dt:
            upcoming_meal = next((m for m in meals if m["start"] >= curr), None)
            if upcoming_meal and curr == upcoming_meal["start"]:
                schedule.append({
                    "time": f"{cls.format_time(curr)} - {cls.format_time(upcoming_meal['end'])}",
                    "type": "三餐補給",
                    "title": upcoming_meal["name"],
                    "note": "放下手邊工作，好好吃飯補充能量"
                })
                curr = upcoming_meal["end"]
                need_rest = False
                continue

            next_barrier = upcoming_meal["start"] if upcoming_meal else sleep_dt
            avail_mins = int((next_barrier - curr).total_seconds() // 60)

            if avail_mins <= 0:
                curr = next_barrier
                continue

            if any(t.remaining > 0 for t in tasks):
                if need_rest and custom_rest_mins > 0:
                    rest_duration = min(custom_rest_mins, avail_mins)
                    end_rest = curr + timedelta(minutes=rest_duration)
                    schedule.append({
                        "time": f"{cls.format_time(curr)} - {cls.format_time(end_rest)}",
                        "type": "智能休息",
                        "title": f"☕ {rest_duration}分鐘中場休息（伸展、喝水、遠眺）",
                        "note": "讓大腦適度放鬆，提升下一階段效率"
                    })
                    curr = end_rest
                    need_rest = False
                    continue

                while tasks[task_idx].remaining <= 0:
                    task_idx = (task_idx + 1) % len(tasks)

                current_task = tasks[task_idx]
                chunk_mins = min(60, current_task.remaining, avail_mins)

                if chunk_mins < 15 and avail_mins < current_task.remaining:
                    end_buf = curr + timedelta(minutes=avail_mins)
                    schedule.append({
                        "time": f"{cls.format_time(curr)} - {cls.format_time(end_buf)}",
                        "type": "自由緩衝",
                        "title": "🌿 餐前/睡前彈性緩衝時間",
                        "note": "整理桌面、準備下一階段"
                    })
                    curr = end_buf
                    continue

                end_task = curr + timedelta(minutes=chunk_mins)
                is_split = current_task.total_mins > 60
                part_label = f" (第 {current_task.part} 階段)" if is_split else ""

                schedule.append({
                    "time": f"{cls.format_time(curr)} - {cls.format_time(end_task)}",
                    "type": "專注任務",
                    "title": f"📌 {current_task.name}{part_label}",
                    "note": f"本段執行 {chunk_mins} 分鐘"
                })

                curr = end_task
                current_task.remaining -= chunk_mins

                if current_task.remaining > 0:
                    current_task.part += 1

                if any(t.remaining > 0 for t in tasks):
                    if custom_rest_mins > 0:
                        need_rest = True
                    if exec_mode == "interleave":
                        task_idx = (task_idx + 1) % len(tasks)
                    elif exec_mode == "sequential" and current_task.remaining <= 0:
                        task_idx = (task_idx + 1) % len(tasks)
            else:
                end_free = next_barrier
                schedule.append({
                    "time": f"{cls.format_time(curr)} - {cls.format_time(end_free)}",
                    "type": "自由時間",
                    "title": "✨ 自由支配 / 休閒娛樂 / 彈性預留",
                    "note": "今日預定任務已全數規劃完畢！"
                })
                curr = end_free

        schedule.append({
            "time": f"{cls.format_time(sleep_dt)} - 隔日",
            "type": "睡眠休息",
            "title": "🌙 晚安，準備就寢",
            "note": "保持充足睡眠，明天繼續加油！"
        })

        unscheduled = [f"{t.name}(剩{t.remaining}分)" for t in tasks if t.remaining > 0]
        mode_text = "「單項徹底完成」" if exec_mode == "sequential" else "「多項穿插交替」"
        if unscheduled:
            butler_msg = f"⚠️ 主人提醒（{mode_text}模式）：清醒時間扣掉三餐與休息後稍嫌不足，以下任務未能排完：{', '.join(unscheduled)}。"
        else:
            butler_msg = f"✅ 報告主人！已依照{mode_text}模式為您妥善排程，並自動穿插 {custom_rest_mins} 分鐘休息與三餐時間。"

        return schedule, butler_msg


# --- 4. iOS 手機版狀態管理（控制動態增減欄位） ---
if "task_rows" not in st.session_state:
    st.session_state.task_rows = [
        {"id": 1, "name": "國文", "hours": 2.0},
        {"id": 2, "name": "數學", "hours": 1.5},
    ]
    st.session_state.next_id = 3


def add_row():
    st.session_state.task_rows.append({"id": st.session_state.next_id, "name": "", "hours": 1.0})
    st.session_state.next_id += 1


def remove_row(row_id: int):
    if len(st.session_state.task_rows) > 1:
        st.session_state.task_rows = [r for r in st.session_state.task_rows if r["id"] != row_id]


# --- 5. iOS 手機版觸控介面 ---
st.title("🎩 AI 智能排程管家")
st.caption("專為手機觸控設計：支援動態欄位、插入排序法、長時段自動拆分與三餐標記。")

# 作息與休息設定（手機觸控滾輪與數字加減器）
with st.container(border=True):
    st.markdown("**⏰ 作息與休息設定**")
    c1, c2, c3 = st.columns(3)
    with c1:
        wake_time = st.time_input("☀️ 起床時間", value=datetime.strptime("08:00", "%H:%M").time())
    with c2:
        sleep_time = st.time_input("🌙 睡覺時間", value=datetime.strptime("23:00", "%H:%M").time())
    with c3:
        rest_mins = st.number_input("☕ 休息(分鐘)", min_value=0, max_value=60, value=15, step=5)

# 排程模式與插入排序策略
with st.container(border=True):
    st.markdown("**⚙️ 排程與排序策略**")
    exec_choice = st.radio(
        "🔀 執行方式：",
        options=["單項徹底完成（深度專注）", "每小時穿插交替（保持新鮮感）"],
        horizontal=True
    )
    exec_mode = "sequential" if "徹底完成" in exec_choice else "interleave"

    sort_choice = st.selectbox(
        "📊 排序順序（插入排序法）：",
        options=["短時間優先 (成就感)", "長時間優先 (先難後易)", "依輸入順序"],
        index=0
    )
    sort_map = {
        "依輸入順序": "none",
        "短時間優先 (成就感)": "asc",
        "長時間優先 (先難後易)": "desc"
    }
    sort_mode = sort_map[sort_choice]

# 動態欄位輸入區
header_col1, header_col2 = st.columns([3, 1])
with header_col1:
    st.markdown("### 📝 學習 / 活動項目")
with header_col2:
    st.button("➕ 新增欄位", on_click=add_row, use_container_width=True)

for idx, row in enumerate(st.session_state.task_rows):
    rid = row["id"]
    col_subj, col_hr, col_del = st.columns([3, 2, 1])
    with col_subj:
        row["name"] = st.text_input(
            f"項目 #{idx + 1}",
            value=row["name"],
            placeholder="例如：英文",
            key=f"subj_{rid}"
        )
    with col_hr:
        row["hours"] = st.number_input(
            "時數(小時)",
            min_value=0.1,
            max_value=24.0,
            value=float(row["hours"]),
            step=0.5,
            key=f"hr_{rid}"
        )
    with col_del:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        st.button(
            "✕",
            key=f"del_{rid}",
            on_click=remove_row,
            args=(rid,),
            disabled=(len(st.session_state.task_rows) <= 1),
            use_container_width=True
        )

st.divider()

# 執行規劃按鈕
if st.button("✨ 請管家為我規劃今日行程", type="primary", use_container_width=True):
    tasks = []
    has_error = False

    for idx, row in enumerate(st.session_state.task_rows, start=1):
        subj = row["name"].strip()
        hrs = row["hours"]
        if not subj:
            st.warning(f"⚠️ 第 {idx} 列的「項目名稱」尚未填寫喔！")
            has_error = True
            break
        tasks.append(StudyTask(subj, hrs))

    if not has_error:
        schedule, msg = SmartSchedulerLogic.generate_schedule(
            wake_t=wake_time,
            sleep_t=sleep_time,
            custom_rest_mins=int(rest_mins),
            exec_mode=exec_mode,
            sort_mode=sort_mode,
            tasks=tasks
        )

        if not schedule:
            st.warning(msg)
        else:
            if "⚠️" in msg:
                st.warning(msg)
            else:
                st.success(msg)

            # 類別對應色標
            badge_colors = {
                "三餐補給": "orange",
                "智能休息": "green",
                "專注任務": "blue",
                "生活儀式": "violet",
                "睡眠休息": "gray",
                "自由時間": "gray",
                "自由緩衝": "gray",
            }

            st.subheader("📅 今日專屬時間表")
            for item in schedule:
                with st.container(border=True):
                    c_time, c_tag = st.columns([3, 1])
                    c_time.markdown(f"**⏰ {item['time']}**")
                    color = badge_colors.get(item["type"], "gray")
                    c_tag.markdown(f":{color}-background[**{item['type']}**]")
                    st.markdown(f"#### {item['title']}")
                    st.caption(item["note"])
