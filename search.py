import csv
import os
import sys
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
import streamlit as st
from pycomcigan import TimeTable, get_school_code

# -----------------------------
# 1. 파일 경로 처리 (exe/웹 공용)
# -----------------------------
def get_resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath("."), relative_path)

# -----------------------------
# 2. 정밀 이름 & 과목 매칭 로직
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

    # 1. 성씨(첫 글자) 불일치 시 무조건 제외
    if search_clean[0] != value_clean[0]:
        return False

    # 2. 풀네임 일치 또는 포함 관계
    if search_clean == value_clean or search_clean in value_clean:
        return True

    # 3. 마지막 글자 생략/가려짐 패턴 (예: "오주희" ↔ "오주")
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

    # "국어" 검색 시 "중국어", "한국어" 등 제외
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
# 3. 개별 학교 조회 함수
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
# 4. Streamlit UI & Custom CSS (사이트 꾸미기)
# -----------------------------
st.set_page_config(
    page_title="컴시간 시간표 검색기",
    page_icon="🏫",
    layout="centered"
)

# ★ 사이트 디자인 custom CSS (이 부분을 수정하여 꾸밀 수 있습니다!)
st.markdown("""
    <style>
    /* 배경색 및 폰트 설정 */
    .stApp {
        background-color: #f8fafc;
    }
    
    /* 메인 타이틀 커스텀 */
    .main-header {
        background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
        padding: 24px 20px;
        border-radius: 16px;
        color: white;
        text-align: center;
        margin-bottom: 20px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    }
    .main-header h2 {
        color: #38bdf8;
        margin: 0 0 6px 0;
        font-size: 22px;
    }
    .main-header p {
        color: #94a3b8;
        margin: 0;
        font-size: 13px;
    }

    /* 검색 버튼 스타일 (모바일 터치 최적화) */
    div.stButton > button:first-child {
        background: linear-gradient(135deg, #0284c7 0%, #0369a1 100%);
        color: white;
        border: none;
        border-radius: 12px;
        height: 3.2em;
        font-size: 16px;
        font-weight: bold;
        box-shadow: 0 4px 6px -1px rgba(2, 132, 199, 0.3);
        transition: all 0.2s ease-in-out;
    }
    div.stButton > button:first-child:hover {
        background: linear-gradient(135deg, #0369a1 0%, #075985 100%);
        transform: translateY(-1px);
    }

    /* 결과 카드 상자 스타일 */
    .stExpander {
        background-color: #ffffff;
        border-radius: 12px;
        border: 1px solid #e2e8f0;
        box-shadow: 0 1px 3px 0 rgba(0, 0, 0, 0.05);
        margin-bottom: 12px;
    }
    </style>
""", unsafe_allow_html=True)

# 헤더 영역
st.markdown("""
    <div class="main-header">
        <h2>🏫 컴시간 시간표 검색기</h2>
        <p>PC & 스마트폰 언제 어디서나 초고속 검색</p>
    </div>
""", unsafe_allow_html=True)

col1, col2 = st.columns(2)
with col1:
    school_type = st.radio("학교급 선택", ["중학교", "고등학교"], horizontal=True)
with col2:
    region_filter = st.selectbox("지역 선택 (선택)", ["전체", "서울특별시", "경기도", "인천광역시", "부산광역시", "대구광역시", "광주광역시", "대전광역시", "울산광역시", "세종특별자치시", "강원특별자치도", "충청북도", "충청남도", "전북특별자치도", "전라남도", "경상북도", "경상남도", "제주특별자치도"])

col3, col4 = st.columns(2)
with col3:
    teacher_search = st.text_input("선생님 이름 (필수)", placeholder="예: 오주희")
with col4:
    subject_search = st.text_input("과목명 (선택)", placeholder="예: 국어")

search_btn = st.button("🚀 초고속 검색 시작", use_container_width=True)

if search_btn:
    if not teacher_search.strip():
        st.warning("⚠️ 선생님 이름을 입력해 주세요!")
    else:
        csv_path = get_resource_path("schools.csv")
        
        try:
            with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                schools_set = set()
                
                for row in reader:
                    if row.get("학교급", "").strip() != school_type:
                        continue
                    if region_filter != "전체":
                        s_address = row.get("소재지도로명주소", "") or row.get("주소", "") or row.get("시도", "")
                        if region_filter not in s_address:
                            continue
                    
                    s_name = row.get("학교명", "").strip()
                    if s_name:
                        schools_set.add(s_name)
                
                schools = sorted(list(schools_set))
        except Exception as e:
            st.error(f"❌ 'schools.csv' 파일을 읽지 못했습니다: {e}")
            st.stop()

        if not schools:
            st.warning("선택 조건에 해당하는 학교 목록이 없습니다.")
            st.stop()

        st.info(f"📍 [{school_type} / {region_filter}] 총 {len(schools)}개 학교를 검사합니다.")
        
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
                status_text.text(f"🚀 검색 진행 중... ({completed_count}/{total_schools})")

                res = future.result()
                if res:
                    raw_results.append(res)

        status_text.empty()
        progress_bar.empty()

        # 결과 중복 통합
        final_results = {}
        for school_name, found in raw_results:
            if school_name not in final_results:
                final_results[school_name] = set(found)
            else:
                final_results[school_name].update(found)

        # 결과 출력
        st.subheader("🎉 검색 결과")
        if not final_results:
            st.warning("조건에 해당하는 검색 결과가 없습니다.")
        else:
            st.success(f"총 {len(final_results)}개 학교에서 일치 항목을 찾았습니다!")
            
            weekdays = ["월요일", "화요일", "수요일", "목요일", "금요일"]
            for school_name, found_set in final_results.items():
                sorted_found = sorted(list(found_set), key=lambda x: (x[0], x[1], x[2], x[3]))
                
                with st.expander(f"🏫 {school_name}", expanded=True):
                    for (grade, class_no, day_no, period_no, subject, teacher) in sorted_found:
                        day = weekdays[day_no] if day_no < 5 else str(day_no)
                        st.write(f"• **{grade}학년 {class_no}반** | {day} {period_no + 1}교시 | `{subject}` | **{teacher}**")