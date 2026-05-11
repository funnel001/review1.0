import streamlit as st
import pandas as pd
import google.generativeai as genai
import plotly.express as px
import io
import json

# ==========================================
# 1. 페이지 설정 및 디자인
# ==========================================
st.set_page_config(page_title="Insight Dashboard", layout="wide")

st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&display=swap');
    html, body, [data-testid="stAppViewContainer"] { background-color: #101012; color: #E5E5E7; font-family: 'Noto Sans KR', sans-serif !important; }
    [data-testid="stSidebar"] { background-color: #1C1C1E; border-right: 1px solid #2C2C2E; }
    .main-title { font-size: 32px; font-weight: 700; color: #FFFFFF; margin-bottom: 30px; border-left: 6px solid #3182F6; padding-left: 15px; }
    .toss-card { background-color: #1C1C1E; padding: 24px; border-radius: 24px; border: 1px solid #2C2C2E; margin-bottom: 20px; box-shadow: 0 8px 16px rgba(0,0,0,0.2); }
    .tag-negative { background-color: rgba(240, 68, 82, 0.1); color: #F04452; padding: 2px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; }
    .issue-item { border-bottom: 1px solid #2C2C2E; padding: 15px 0; }
    </style>
""", unsafe_allow_index=True)

# ==========================================
# 2. 분석 로직 (Gemini AI)
# ==========================================
def run_ai_analysis(df, api_key):
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')
    results = []
    p_bar = st.progress(0)
    
    for i, text in enumerate(df['후기내용']):
        prompt = f"다음 고객 후기를 분석해 JSON으로만 응답하세요. 예: {{\"keywords\": \"가격, 불만\", \"sentiment\": \"부정\"}}. 후기: {text}"
        try:
            res = model.generate_content(prompt).text.strip()
            # JSON만 추출하기 위한 처리
            clean_res = res.replace('```json', '').replace('```', '').strip()
            data = json.loads(clean_res)
            results.append({"핵심키워드": data['keywords'], "감성분류": data['sentiment']})
        except:
            results.append({"핵심키워드": "분석불가", "감성분류": "중립"})
        p_bar.progress((i + 1) / len(df))
    return pd.DataFrame(results)

# ==========================================
# 3. 사이드바 제어
# ==========================================
if "data" not in st.session_state: st.session_state.data = None

with st.sidebar:
    st.markdown("## ⚙️ 설정")
    api_key = st.text_input("Gemini API Key", type="password", help="구글 AI 스튜디오에서 발급받은 키를 입력하세요.")
    uploaded_file = st.file_uploader("후기 엑셀 업로드 (.xlsx)", type=["xlsx"])
    
    if uploaded_file and api_key and st.button("🚀 분석 시작"):
        raw_df = pd.read_excel(uploaded_file)
        analysis_df = run_ai_analysis(raw_df, api_key)
        final_df = pd.concat([raw_df, analysis_df], axis=1)
        final_df['작성월'] = pd.to_datetime(final_df['작성월'], errors='coerce')
        st.session_state.data = final_df.sort_values('작성월', ascending=False)
        st.success("분석이 완료되었습니다!")

# ==========================================
# 4. 대시보드 화면
# ==========================================
if st.session_state.data is not None:
    df = st.session_state.data
    st.markdown("<div class='main-title'>통합 후기 분석 대시보드</div>", unsafe_allow_index=True)

    # 차트 1: 평점 추이
    st.markdown('<div class="toss-card">', unsafe_allow_index=True)
    trend_data = df.groupby(df['작성월'].dt.strftime('%Y-%m'))[['총점']].mean().reset_index()
    fig = px.line(trend_data, x='작성월', y='총점', markers=True, title="월별 만족도 추이", color_discrete_sequence=['#3182F6'])
    fig.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#E5E5E7')
    st.plotly_chart(fig, use_container_width=True)
    st.markdown('</div>', unsafe_allow_index=True)

    # 섹션: 긍부정 & 이슈 리스트
    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown('<div class="toss-card">', unsafe_allow_index=True)
        st.subheader("긍/부정 비율")
        sent_counts = df['감성분류'].value_counts().reset_index()
        fig_pie = px.pie(sent_counts, values='count', names='감성분류', hole=0.4, color_discrete_map={'긍정':'#3182F6', '부정':'#F04452'})
        st.plotly_chart(fig_pie, use_container_width=True)
        st.markdown('</div>', unsafe_allow_index=True)
        
    with col2:
        st.markdown('<div class="toss-card">', unsafe_allow_index=True)
        st.subheader("실시간 부정 이슈")
        neg_df = df[df['감성분류'] == '부정'].head(5)
        for _, row in neg_df.iterrows():
            st.markdown(f"<div class='issue-item'><span class='tag-negative'>부정</span> {row['후기내용'][:50]}...</div>", unsafe_allow_index=True)
        st.markdown('</div>', unsafe_allow_index=True)

    # 결과 다운로드
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False)
    st.download_button("📥 분석 결과 엑셀 다운로드", output.getvalue(), "analysis_result.xlsx")
else:
    st.info("사이드바에서 API 키를 입력하고 엑셀 파일을 업로드해주세요.")

