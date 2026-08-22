import streamlit as st

# 페이지 기본 설정
st.set_page_config(page_title="컴시간 시간표 검색기", layout="centered")

# 상단 헤더 (JPG 이미지 로드)
st.markdown(
    """
    <div style="background-color: #1e293b; padding: 25px; border-radius: 12px; text-align: center; color: white; margin-bottom: 25px;">
        <div style="display: flex; align-items: center; justify-content: center; gap: 12px;">
            <img src="app/static/logo.jpg" width="45" style="object-fit: contain;">
            <h1 style="margin: 0; font-size: 1.8rem; font-weight: 700; color: #ffffff;">컴시간 시간표 검색기</h1>
        </div>
        <p style="margin-top: 10px; margin-bottom: 0; opacity: 0.8; font-size: 0.95rem;">PC & 스마트폰 언제 어디서나 초고속 검색</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# 1행: 학교급 및 지역 선택
col1, col2 = st.columns(2)
with col1:
    school_type = st.radio("학교급 선택", ["중학교", "고등학교"], horizontal=True)
with col2:
    region = st.selectbox("지역 선택 (선택)", ["전체", "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종", "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주"])

# 2행: 선생님 및 과목명 입력창
col3, col4 = st.columns(2)
with col3:
    teacher_name = st.text_input("선생님 이름 (필수)", placeholder="예: 홍길동")
with col4:
    subject_name = st.text_input("과목명 (선택)", placeholder="예: 국어")

# 검색 버튼
if st.button("🚀 초고속 검색 시작", use_container_width=True):
    if not teacher_name:
        st.warning("선생님 이름을 입력해주세요!")
    else:
        st.success(f"'{teacher_name}' 선생님 검색 결과입니다.")
