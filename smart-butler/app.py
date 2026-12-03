import streamlit as st
import re
from datetime import datetime, timedelta

# 網頁基本設定（支援 iOS 加入主畫面全螢幕模式）
st.set_page_config(
    page_title="AI 智能排程管家",
    page_icon="🎩",
    layout="centered",
    initial_sidebar_state="collapsed"
)

class SmartSchedulerLogic:
    @staticmethod
    def parse_duration_minutes(text: str) -> int:
        text = text.replace("兩", "2").replace("半", ".5")
        total_mins = 0
        hr_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:個?小時|hr|h)', text, re.IGNORECASE)
        if hr_match:
            total_mins += int(float(hr_match.group(1)) * 60)
        min_match = re.search(r'(\d+)\s*(?:分鐘|分|min|m)(?!\w)', text, re.IGNORECASE)
        if min_match:
            total_mins += int(min_match.group(1))
        if total_mins == 0:
            num_match = re.search(r'(\d+(?:\.\d+)?)', text)
            if num_match:
                val = float(num_match.group(1))
                total_mins = int(val * 60) if val <= 10 else int(val)
        return total_mins

    @classmethod
    def parse_tasks(cls, raw_text: str) -> list[dict]:
        lines = re.split(r'[\n,，、]+', raw_text.strip())
        tasks = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            mins = cls.parse_duration_minutes(line)
            if mins <= 0:
                continue
            name = re.sub(r'(\d+(?:\.\d+)?|兩|半)\s*(?:個?小時|hr|h|分鐘|分|min|m)?', '', line, flags=re.IGNORECASE).strip()
            if not name:
                name = "專注活動"
            tasks.append({"name": name, "remaining": mins, "part": 1, "total_mins": mins})
        return tasks

    @staticmethod
    def format_time(dt: datetime) -> str:
        return dt.strftime("%H:%M")

    @classmethod
    def generate_schedule(cls, wake_t, sleep_t, custom_rest_mins: int, mode: str, raw_tasks: str):
        base_date = datetime(2026, 1, 1)
        wake_dt = base_date.replace(hour=wake_t.hour, minute=wake_t.minute)
        sleep_dt = base_date.replace(hour=sleep_t.hour, minute=sleep_t.minute)

        if sleep_dt <= wake_dt:
            sleep_dt += timedelta(days=1)

        tasks = cls.parse_tasks(raw_tasks)
        if not tasks:
            return [], "主人，您似乎還沒有輸入有效的活動與時間喔！"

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

        morning_prep_end = min(wake_dt + timedelta(minutes=30), sleep_dt)
        if morning_prep_end > curr:
            schedule.append({
                "時間區段": f"{cls.format_time(curr)} - {cls.format_time(morning_prep_end)}",
                "類別": "生活儀式",
                "活動內容": "☀️ 起床洗漱、喝杯溫水喚醒大腦",
                "管家備註": "開啟美好的一天"
            })
            curr = morning_prep_end

        task_idx = 0
        need_rest = False

        while curr < sleep_dt:
            upcoming_meal = next((m for m in meals if m["start"] >= curr), None)
            if upcoming_meal and curr == upcoming_meal["start"]:
                schedule.append({
                    "時間區段": f"{cls.format_time(curr)} - {cls.format_time(upcoming_meal['end'])}",
                    "類別": "三餐補給",
                    "活動內容": upcoming_meal["name"],
                    "管家備註": "放下手邊工作，好好吃飯補充能量"
                })
                curr = upcoming_meal["end"]
                need_rest = False
                continue

            next_barrier = upcoming_meal["start"] if upcoming_meal else sleep_dt
            avail_mins = int((next_barrier - curr).total_seconds() // 60)

            if avail_mins <= 0:
                curr = next_barrier
                continue

            if any(t["remaining"] > 0 for t in tasks):
                if need_rest and custom_rest_mins > 0:
                    rest_duration = min(custom_rest_mins, avail_mins)
                    end_rest = curr + timedelta(minutes=rest_duration)
                    schedule.append({
                        "時間區段": f"{cls.format_time(curr)} - {cls.format_time(end_rest)}",
                        "類別": "智能休息",
                        "活動內容": f"☕ {rest_duration}分鐘中場休息",
                        "管家備註": "伸展、喝水、遠眺放鬆大腦"
                    })
                    curr = end_rest
                    need_rest = False
                    continue

                while tasks[task_idx]["remaining"] <= 0:
                    task_idx = (task_idx + 1) % len(tasks)

                current_task = tasks[task_idx]
                chunk_mins = min(60, current_task["remaining"], avail_mins)

                if chunk_mins < 15 and avail_mins < current_task["remaining"]:
                    end_buf = curr + timedelta(minutes=avail_mins)
                    schedule.append({
                        "時間區段": f"{cls.format_time(curr)} - {cls.format_time(end_buf)}",
                        "類別": "自由緩衝",
                        "活動內容": "🌿 餐前/睡前彈性緩衝",
                        "管家備註": "整理桌面、準備下一階段"
                    })
                    curr = end_buf
                    continue

                end_task = curr + timedelta(minutes=chunk_mins)
                is_split = current_task["total_mins"] > 60
                part_label = f" (第 {current_task['part']} 階段)" if is_split else ""

                schedule.append({
                    "時間區段": f"{cls.format_time(curr)} - {cls.format_time(end_task)}",
                    "類別": "專注任務",
                    "活動內容": f"📌 {current_task['name']}{part_label}",
                    "管家備註": f"本段執行 {chunk_mins} 分鐘"
                })

                curr = end_task
                current_task["remaining"] -= chunk_mins

                if current_task["remaining"] > 0:
                    current_task["part"] += 1

                if any(t["remaining"] > 0 for t in tasks):
                    if custom_rest_mins > 0:
                        need_rest = True
                    if mode == "interleave":
                        task_idx = (task_idx + 1) % len(tasks)
                    elif mode == "sequential" and current_task["remaining"] <= 0:
                        task_idx = (task_idx + 1) % len(tasks)
            else:
                end_free = next_barrier
                schedule.append({
                    "時間區段": f"{cls.format_time(curr)} - {cls.format_time(end_free)}",
                    "類別": "自由時間",
                    "活動內容": "✨ 自由支配 / 休閒娛樂",
                    "管家備註": "今日預定任務已全數規劃完畢！"
                })
                curr = end_free

        schedule.append({
            "時間區段": f"{cls.format_time(sleep_dt)} - 隔日",
            "類別": "睡眠休息",
            "活動內容": "🌙 晚安，準備就寢",
            "管家備註": "保持充足睡眠，明天繼續加油！"
        })

        unscheduled = [f"{t['name']}(剩{t['remaining']}分)" for t in tasks if t["remaining"] > 0]
        mode_text = "「單項徹底完成」" if mode == "sequential" else "「多項穿插交替」"
        if unscheduled:
            butler_msg = f"⚠️ 主人提醒（{mode_text}模式）：清醒時間扣掉三餐與休息後稍嫌不足，以下任務未能排完：{', '.join(unscheduled)}。"
        else:
            butler_msg = f"✅ 報告主人！已依照{mode_text}模式為您妥善排程，並自動穿插 {custom_rest_mins} 分鐘休息與三餐時間。"

        return schedule, butler_msg

# --- 手機介面設計 ---
st.title("🎩 AI 智能排程管家")
st.caption("設定您的作息與待辦事項，管家自動為您拆分長時段、安插休息與三餐。")

# 1. 作息與休息時間設定（iOS 原生時間滾輪）
col1, col2, col3 = st.columns(3)
with col1:
    wake_time = st.time_input("☀️ 起床時間", value=datetime.strptime("08:00", "%H:%M").time())
with col2:
    sleep_time = st.time_input("🌙 睡覺時間", value=datetime.strptime("23:00", "%H:%M").time())
with col3:
    rest_mins = st.number_input("☕ 休息(分鐘)", min_value=0, max_value=60, value=15, step=5)

# 2. 排程模式選擇
mode_choice = st.radio(
    "🔀 活動安排方式：",
    options=["一件事徹底做完，再做下一件（深度專注）", "不同活動每小時穿插交替做（保持新鮮感）"],
    horizontal=False
)
mode_code = "sequential" if "徹底做完" in mode_choice else "interleave"

# 3. 待辦事項輸入
raw_tasks = st.text_area(
    "📝 今天要做哪些事情與時長？（可用換行或逗號分隔）",
    value="數學兩小時\n運動1小時\n寫Python程式2小時",
    height=110
)

# 4. 規劃按鈕
if st.button("✨ 請管家為我規劃今日行程", type="primary", use_container_width=True):
    schedule, msg = SmartSchedulerLogic.generate_schedule(wake_time, sleep_time, rest_mins, mode_code, raw_tasks)
    if not schedule:
        st.warning(msg)
    else:
        if "⚠️" in msg:
            st.warning(msg)
        else:
            st.success(msg)

        # 手機版卡片式時間軸顯示（比傳統表格更適合小螢幕閱讀）
        st.subheader("📅 今日專屬時間表")
        for item in schedule:
            with st.container(border=True):
                c_time, c_tag = st.columns([2, 1])
                c_time.markdown(f"**⏰ {item['時間區段']}**")
                c_tag.markdown(f"`{item['類別']}`")
                st.markdown(f"#### {item['活動內容']}")
                st.caption(item['管家備註'])