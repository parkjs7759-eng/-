import csv
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import streamlit as st
from PIL import Image
from pycomcigan import TimeTable, get_school_code

# -----------------------------
# 1. 정밀 매칭 로직
# -----------------------------
def clean_string(text):
    if not text:
        return ""
    return re.sub(r'[^a-zA-Z0-9가-힣]', '', str(text))

def name_match(search, value):
    search_clean = clean_string(search)
    value_clean = clean_string(value)

    if not search_clean or not value_clean:
        return False

    if search_clean[0] != value_clean[0]:
        return False

    if search_clean == value_clean or search_clean in value_clean:
        return True

    if len(search_clean) >= 3 and len(value_clean) == 2:
        if search_clean[:2] == value_clean:
            return True

    return False

def subject_match(search, value):
    if not search or not search.strip():
        return True

    search_clean = clean_string(search)
    value_clean = clean_string(value)

    if not search_clean or not value_clean:
        return False

    if search_clean == value_clean:
        return True

    if len(value_clean) > len(search_clean):
        idx = value_clean.find(search_clean)
        if idx > 0:
            prefix = value_clean[:idx]
            excluded_prefixes = ["중", "한", "외", "모", "동양", "서양"]
            if any(prefix.endswith(p) for p in excluded_prefixes):
                return False

    return search_clean in value_clean

def find_school(school_name):
    try:
        result = get_school_code(school_name)
    except Exception:
        return None

    if not result:
        return None

    for item in result:
        if not isinstance(item, (list, tuple)) or len(item) != 4:
            continue
        values = [str(x).strip() for x in item]
        for value in values:
            if value == school_name:
                return values
    return None

# -----------------------------
# 2. 개별 학교 조회 함수
# -----------------------------
def search_single_school(school_name, teacher_search, subject_search):
    try:
        if find_school(school_name) is None:
            return None

        timetable = TimeTable(school_name, week_num=0)
        data = timetable.timetable
        found = []
        seen = set()

        for grade in range(1, len(data)):
            grade_data = data[grade]
            if not grade_data: continue
            for class_no in range(1, len(grade_data)):
                class_data = grade_data[class_no]
                if not class_data: continue
                for day_no, day_data in enumerate(class_data):
                    if not day_data: continue
                    for period_no, lesson in enumerate(day_data):
                        if lesson is None: continue
                        teacher = str(getattr(lesson, "teacher", "")).strip()
                        subject = str(getattr(lesson, "subject", "")).strip()

                        if name_match(teacher_search, teacher) and subject_match(subject_search, subject):
                            item = (grade, class_no, day_no, period_no, subject, teacher)
                            if item not in seen:
                                seen.add(item)
                                found.append(item)

        if found:
            return (school_name, found)
    except Exception:
        pass
    return None

# -----------------------------
# 3. Streamlit UI
# -----------------------------
st.set_page_config(
    page_title="부산 컴시간 선생님 검색기",
    page_icon="🏫",
    layout="centered"
)

# 로고 및 상단 헤더
col_logo, col_title = st.columns([1, 4])

with col_logo:
    logo_file = "logo.jpg"
    if os.path.exists(logo_file):
        try:
            img = Image.open(logo_file)
            st.image(img, width=80)
        except Exception:
            st.write("🏫")
    else:
        st.write("🏫")

with col_title:
    st.title("컴시간 시간표 검색기")
    st.caption("📍 부산광역시 학교 전용 초고속 시간표 검색 시스템")

st.markdown("---")

school_type = st.radio("학교급 선택", ["중학교", "고등학교", "전체"], horizontal=True)

col1, col2 = st.columns(2)
with col1:
    teacher_search = st.text_input("선생님 이름 (필수)", placeholder="예: 김철수")
with col2:
    subject_search = st.text_input("과목명 (선택)", placeholder="예: 국어")

search_btn = st.button("🚀 부산 학교 초고속 검색 시작", type="primary", use_container_width=True)

if search_btn:
    if not teacher_search.strip():
        st.warning("⚠️ 선생님 이름을 입력해 주세요!")
    else:
        csv_path = "schools.csv"
        
        try:
            with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                schools_set = set()
                
                for row in reader:
                    row_str = " ".join([str(v) for v in row.values()])
                    
                    # 1. 부산 관련 단어가 하나라도 들어있는지 검사
                    if "부산" not in row_str:
                        continue
                    
                    # 2. 학교급 선택 적용 (전체선택 시 필터 생략)
                    if school_type != "전체":
                        if school_type == "중학교" and "중" not in row_str:
                            continue
                        if school_type == "고등학교" and "고" not in row_str:
                            continue
                    
                    # 3. 학교 이름 추출
                    s_name = ""
                    for key, val in row.items():
                        if key and "학교명" in key:
                            s_name = str(val).strip()
                            break
                    if not s_name:
                        for val in row.values():
                            val_str = str(val).strip()
                            if val_str.endswith("중학교") or val_str.endswith("고등학교") or val_str.endswith("학교"):
                                s_name = val_str
                                break

                    if s_name:
                        schools_set.add(s_name)
                
                schools = sorted(list(schools_set))
        except Exception as e:
            st.error(f"❌ 'schools.csv' 파일을 읽지 못했습니다: {e}")
            st.stop()

        if not schools:
            st.warning("CSV 파일에서 부산 지역 조건에 맞는 학교 목록을 찾지 못했습니다.")
            st.stop()

        st.info(f"📍 [부산광역시 {school_type}] 총 {len(schools)}개 학교를 검사합니다.")
        
        progress_bar = st.progress(0)
        status_text = st.empty()
        
        raw_results = []
        completed_count = 0
        total_schools = len(schools)

        max_workers = 15
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_school = {
                executor.submit(search_single_school, school, teacher_search, subject_search): school 
                for school in schools
            }

            for future in as_completed(future_to_school):
                completed_count += 1
                progress_bar.progress(completed_count / total_schools)
                status_text.text(f"🚀 부산 학교 검색 진행 중... ({completed_count}/{total_schools})")

                res = future.result()
                if res:
                    raw_results.append(res)

        status_text.empty()
        progress_bar.empty()

        final_results = {}
        for school_name, found in raw_results:
            if school_name not in final_results:
                final_results[school_name] = set(found)
            else:
                final_results[school_name].update(found)

        st.subheader("🎉 검색 결과")
        if not final_results:
            st.warning("일치하는 시간표 결과를 찾지 못했습니다.")
        else:
            st.success(f"총 {len(final_results)}개 부산 학교에서 검색 결과를 찾았습니다!")
            
            weekdays = ["월요일", "화요일", "수요일", "목요일", "금요일"]
            for school_name, found_set in final_results.items():
                sorted_found = sorted(list(found_set), key=lambda x: (x[0], x[1], x[2], x[3]))
                
                with st.expander(f"🏫 {school_name}", expanded=True):
                    for (grade, class_no, day_no, period_no, subject, teacher) in sorted_found:
                        day = weekdays[day_no] if day_no < 5 else str(day_no)
                        st.write(f"• **{grade}학년 {class_no}반** | {day} {period_no + 1}교시 | `{subject}` | **{teacher}**")
