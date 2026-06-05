import streamlit as st
import pdfplumber
import anthropic
import io
from datetime import date

# ── 페이지 설정 ──
st.set_page_config(
    page_title="생기부 AI 분석기 · 고3 담임 전용",
    page_icon="📊",
    layout="wide"
)

# ── CSS 스타일 ──
st.markdown("""
<style>
    .main-title {
        font-size: 28px; font-weight: 900; color: #1e1b4b;
        padding: 10px 0 4px;
    }
    .sub-title {
        font-size: 14px; color: #6366f1; margin-bottom: 20px;
    }
    .score-card {
        background: linear-gradient(135deg, #4f46e5, #7c3aed);
        color: white; border-radius: 12px; padding: 16px 20px;
        margin: 8px 0;
    }
    .result-box {
        background: #f8fafc; border: 1px solid #e2e8f0;
        border-radius: 10px; padding: 16px; margin: 8px 0;
        font-family: 'Malgun Gothic', sans-serif;
        white-space: pre-wrap; font-size: 13px; line-height: 1.8;
    }
    .stButton > button {
        background: #4f46e5; color: white; font-weight: 700;
        border-radius: 8px; border: none; padding: 10px 24px;
        font-size: 14px; width: 100%;
    }
    .stButton > button:hover { background: #3730a3; }
</style>
""", unsafe_allow_html=True)

# ── 분석 프롬프트 ──
def build_prompt(name, career, major, today, content):
    return f"""당신은 대한민국 최고 수준의 수석 입학사정관입니다. 아래 고등학생의 학교생활기록부를 분석하여 역량 진단 보고서를 작성해주세요.

학생명: {name} | 진로 희망: {career} | 계열: {major} | 분석일: {today}

━━━ 핵심 분석 원칙 ━━━

[내신-활동 완전 분리]
100점 만점 활동 점수에 내신 등급을 반영하지 않습니다. "동일 내신 등급대 경쟁자들 사이에서 이 생기부가 얼마나 우수한가"를 판단합니다.

[WHY 기반 탐구 평가]
- 높은 평가: 문제인식(WHY)→가설→탐구설계→수행결과→통찰→확장 구조를 갖춘 탐구
- 낮은 평가: "~를 조사함", "~를 발표함"으로만 끝나는 레시피식 탐구

[AI딸깍 의심 감별 - 건당 탐구력 3점 차감]
다음이 동시에 나타나면 의심:
· 대학원 전문용어 + WHY·가설·통찰 없이 단순 정의 나열
· 수행 과정 불투명, 결론만 있고 과정 없음
· 고등학생이 면접에서 직접 설명하기 어려운 수준

━━━ 평가 항목 및 배점 ━━━

학업역량 40점
- 학업태도(15점): 자기주도 행동·질문·에피소드. 내신 등급 반영 절대 금지.
- 탐구력(25점): WHY기반 탐구 비율. AI딸깍 의심 건당 -3점(최대 -9점).

진로역량 40점
- 전공교과 이수 및 성취 격차(15점)
- 진로 탐색 활동의 질(25점): WHY기반 비율+진로 일관성

공동체역량 20점
- 협업·소통(5점) / 나눔·배려(5점) / 성실성·규칙준수(5점) / 리더십(5점)

━━━ 반드시 아래 형식으로 출력하세요 ━━━

===내신맥락===
주요교과평균등급: X.X등급
전교과평균등급: X.X등급
지원가능대학군: (서술)
동일등급대경쟁력: 우수/평균/보완필요 — (근거 한 줄)

===학업역량===
점수: XX/40점
학업태도점수: XX/15점
학업태도근거: (자기주도 구체 에피소드 포함 2~3문장)
탐구력점수: XX/25점
AI딸깍의심건수: X건
탐구력근거: (WHY기반비율, AI의심여부, 2~3문장)

===진로역량===
점수: XX/40점
전공교과이수점수: XX/15점
전공교과이수근거: (이수현황, 성취격차, 2문장)
진로탐색점수: XX/25점
진로탐색근거: (WHY기반여부, 일관성, 2~3문장)

===공동체역량===
점수: XX/20점
협업소통: XX/5점 — (근거 한 줄)
나눔배려: XX/5점 — (근거 한 줄)
성실성: XX/5점 — (근거 한 줄)
리더십: XX/5점 — (근거 한 줄)

===핵심탐구TOP3===
탐구1키워드: (구체적 소재명)
탐구1유형: WHY기반탐구/레시피식탐구/혼합형/AI딸깍의심
탐구1AI의심: 없음 또는 있음(이유)
탐구1강점: (한 줄)
탐구1한계: (한 줄)
탐구2키워드:
탐구2유형:
탐구2AI의심:
탐구2강점:
탐구2한계:
탐구3키워드:
탐구3유형:
탐구3AI의심:
탐구3강점:
탐구3한계:

===종합진단===
최종점수: XX/100점
동일등급대경쟁력: 상위10%이내/상위10~30%/중간수준/하위권
핵심강점1: (생기부 팩트 기반)
핵심강점2: (생기부 팩트 기반)
핵심보완1: (구체적 보완 방향)
핵심보완2: (구체적 보완 방향)
탈락이유: (입학사정관 입장에서 탈락시킨다면, 1~2문장)

━━━ 학교생활기록부 내용 ━━━
{content}"""


# ── PDF 텍스트 추출 ──
def extract_pdf(uploaded_file):
    parts = []
    with pdfplumber.open(io.BytesIO(uploaded_file.read())) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            parts.append(f"\n{'='*20} {i}페이지 {'='*20}\n")
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    cells = [str(c).strip() if c else '' for c in row]
                    if any(cells):
                        parts.append(' | '.join(cells))
                parts.append('')
            text = page.extract_text(x_tolerance=2, y_tolerance=3)
            if text:
                parts.append(text)
    return '\n'.join(parts).strip()


# ── UI 레이아웃 ──
st.markdown('<div class="main-title">📊 생기부 AI 분석기</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-title">고3 담임 전용 · 학교생활기록부 역량 진단 · powered by Claude</div>', unsafe_allow_html=True)

col_left, col_right = st.columns([1, 2])

with col_left:
    st.subheader("⚙️ 설정")

    api_key = st.text_input(
        "Anthropic API 키",
        type="password",
        placeholder="sk-ant-...",
        help="console.anthropic.com 에서 발급"
    )

    model = st.selectbox("모델 선택", [
        "claude-sonnet-4-6",
        "claude-haiku-4-5-20251001",
        "claude-opus-4-6",
    ])

    st.divider()
    st.subheader("👤 학생 정보")
    name   = st.text_input("학생 이름", placeholder="홍길동")
    career = st.text_input("희망 진로", placeholder="의사, 생명공학연구원 등")
    major  = st.selectbox("희망 계열", [
        "자연과학/공학", "의학/약학/생명과학", "인문사회", "경상",
        "교육", "예체능", "기타"
    ])

    st.divider()
    st.subheader("📄 생기부 입력")
    uploaded = st.file_uploader("PDF 업로드", type=["pdf"])
    manual   = st.text_area("또는 텍스트 직접 붙여넣기", height=180,
                             placeholder="생기부 내용을 복사해서 붙여넣으세요")

    run_btn = st.button("🔍 역량 진단 분석 시작", use_container_width=True)

with col_right:
    st.subheader("📋 분석 결과")

    if run_btn:
        # ── 유효성 검사 ──
        if not api_key:
            st.error("Anthropic API 키를 입력해주세요.")
            st.stop()

        # ── 콘텐츠 준비 ──
        content = ""
        if uploaded:
            with st.spinner("PDF에서 텍스트 추출 중..."):
                try:
                    content = extract_pdf(uploaded)
                    st.success(f"PDF 추출 완료 — {len(content):,}자")
                except Exception as e:
                    st.error(f"PDF 추출 실패: {e}")
                    st.stop()
        elif manual.strip():
            content = manual.strip()
        else:
            st.warning("생기부 PDF를 업로드하거나 텍스트를 붙여넣어 주세요.")
            st.stop()

        if len(content) < 30:
            st.warning("내용이 너무 짧습니다. 생기부 전체를 입력해주세요.")
            st.stop()

        # ── Claude API 호출 ──
        today   = date.today().strftime("%Y년 %m월 %d일")
        prompt  = build_prompt(name or "분석 대상", career or "미기재", major, today,
                               content[:12000])

        result_placeholder = st.empty()
        full_result = ""

        with st.spinner("Claude가 생기부를 분석하고 있습니다..."):
            try:
                client = anthropic.Anthropic(api_key=api_key)
                with client.messages.stream(
                    model=model,
                    max_tokens=4096,
                    messages=[{"role": "user", "content": prompt}]
                ) as stream:
                    for chunk in stream.text_stream:
                        full_result += chunk
                        result_placeholder.markdown(
                            f'<div class="result-box">{full_result}</div>',
                            unsafe_allow_html=True
                        )
            except anthropic.AuthenticationError:
                st.error("API 키가 올바르지 않습니다.")
                st.stop()
            except anthropic.RateLimitError:
                st.error("API 요청 한도를 초과했습니다. 잠시 후 다시 시도해주세요.")
                st.stop()
            except Exception as e:
                st.error(f"오류 발생: {e}")
                st.stop()

        # ── 결과 복사 버튼 ──
        st.download_button(
            label="📥 분석 결과 다운로드(.txt)",
            data=full_result,
            file_name=f"{name or '학생'}_생기부분석_{today}.txt",
            mime="text/plain"
        )

    else:
        st.info("왼쪽에서 API 키, 학생 정보, 생기부를 입력한 후 분석 버튼을 눌러주세요.")
        st.markdown("""
        **사용 방법**
        1. Anthropic API 키 입력 ([발급 안내](https://console.anthropic.com))
        2. 학생 이름·진로·계열 입력
        3. 생기부 PDF 업로드 또는 텍스트 붙여넣기
        4. **역량 진단 분석 시작** 클릭
        """)
