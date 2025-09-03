import streamlit as st
import time
from datetime import datetime
import pandas as pd
from io import BytesIO
from openai import OpenAI
from streamlit_autorefresh import st_autorefresh

# === Google Drive API 連携用 ===
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload
from google.oauth2.service_account import Credentials


# --- Google Drive 保存関数（Google公式API版） ---
def save_to_drive(excel_bytes: bytes, filename: str, folder_id: str):
    # サービスアカウント認証
    creds = Credentials.from_service_account_info(st.secrets["gcp_service_account"])
    service = build("drive", "v3", credentials=creds)

    # アップロード準備
    media = MediaIoBaseUpload(
        BytesIO(excel_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    file_metadata = {"name": filename, "parents": [folder_id]}

    # Drive にアップロード
    service.files().create(
        body=file_metadata,
        media_body=media,
        fields="id"
    ).execute()

    return True


# --- OpenAI API クライアント ---
client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

# セッション初期化
default_states = {
    "step": 0,
    "name": "",
    "student_id": "",
    "brainstorm_text": "",
    "pretest_text": "",
    "wcf_text": "",
    "wl_entries": [],
    "posttest_text": "",
    "finished": False,
    "brainstorm_timer_started": False,
    "pretest_timer_started": False,
    "posttest_timer_started": False,
    "brainstorm_start_time": None,
    "pretest_start_time": None,
    "posttest_start_time": None,
    "wl_start_time": None,
    "brainstorm_elapsed": 0,
    "pretest_elapsed": 0,
    "wl_elapsed": 0,
    "posttest_elapsed": 0,
}
for key, value in default_states.items():
    if key not in st.session_state:
        st.session_state[key] = value

st.set_page_config(layout="wide")

# Step 0: 学習者情報入力
if st.session_state.step == 0:
    st.subheader("氏名、出席番号を入力してください")
    st.session_state.name = st.text_input("名前：", value=st.session_state.name)
    st.session_state.student_id = st.text_input("出席番号：", value=st.session_state.student_id)

    if st.button("次へ (指示ページ)"):
        if st.session_state.name.strip() and st.session_state.student_id.strip():
            st.session_state.step = 1
        else:
            st.warning("氏名、出席番号をすべて入力してください。")

# Step 1: 全体の指示ページ
elif st.session_state.step == 1:
    st.subheader("全体の指示")
    st.markdown("""
    ### 英作文の練習
    これより、パフォーマンステストに向けた英作文の練習を行います。
    以下の3つのタスクで練習しましょう。
                
    1. **ブレインストーミング (10分)**  
    2. **英作文タスク (20分)**   
    3. **振り返り (約10分)**    

    ---
    ブレインストーミングと英作文タスクでは**自動的にタイマーが開始されます**。  
    準備ができたら「次へ」を押してブレインストーミングを開始してください。
    """)
    if st.button("ブレインストーミングを開始"):
        st.session_state.step = 2
        st.session_state.brainstorm_timer_started = True
        st.session_state.brainstorm_start_time = time.time()

# Step 2: ブレインストーミング
elif st.session_state.step == 2:
    st.subheader("ブレインストーミング (10分)")
    st_autorefresh(interval=1000, key="refresh1")

    elapsed = time.time() - st.session_state.brainstorm_start_time
    remaining = max(0, 600 - int(elapsed))
    mins, secs = divmod(remaining, 60)
    st.info(f"残り時間: {mins:02d}:{secs:02d}")
    st.session_state.brainstorm_elapsed = int(elapsed)

    st.session_state.brainstorm_text = st.text_area(
        "英作文のテーマについて、アイデアを書きましょう。\n\n"
        "テーマ: If you were a 90-year-old atomic bomb survivor today, "
        "how would you view the significance of President Obama's speech?\n\n"
        "（もしあなたが今日90歳の原爆被爆者なら、オバマ大統領の演説の意義をどのように捉えるでしょうか？）\n",
        value=st.session_state.brainstorm_text,
        height=300,
        disabled=False
    )

    if st.button("次へ (英作文タスク)"):
        st.session_state.step = 3
        st.session_state.pretest_timer_started = True
        st.session_state.pretest_start_time = time.time()

# Step 3: Pre-Test
elif st.session_state.step == 3:
    st.subheader("英作文タスク (20分)")
    st.markdown("#### 英作文を書いてください\n\n"
                "テーマ: If you were a 90-year-old atomic bomb survivor today, "
                "how would you view the significance of President Obama's speech?\n\n"
                "（もしあなたが今日90歳の原爆被爆者なら、オバマ大統領の演説の意義をどのように捉えるでしょうか？）\n\n"
                "100字以上120字以内で記述しなさい。")
    
    st_autorefresh(interval=1000, key="refresh2", limit=None)
    elapsed = time.time() - st.session_state.pretest_start_time
    remaining = max(0, 1200 - int(elapsed))
    mins, secs = divmod(remaining, 60)
    st.info(f"残り時間: {mins:02d}:{secs:02d}")
    st.session_state.pretest_elapsed = int(elapsed)
    
    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown("#### ブレインストーミングの内容")
        st.markdown(
            f"<div style='height: 350px; padding: 10px; border: 1px solid #ccc; "
            f"border-radius: 5px; background-color: white; overflow-y: auto;'>"
            f"{st.session_state.brainstorm_text.replace('<', '&lt;').replace('>', '&gt;').replace(chr(10), '<br>')}"
            f"</div>",
            unsafe_allow_html=True
        )
    with col2:
        st.markdown("#### 英作文入力欄")
        st.session_state.pretest_text = st.text_area(
            label=" ",
            value=st.session_state.pretest_text,
            height=350,
            label_visibility="collapsed",
            key="essay_input"
        )
        st.markdown(
            f"<div style='margin-top: 4px; text-align: right; font-size: 14px; color: #666;'>"
            f"単語数: {len(st.session_state.pretest_text.split())} / "
            f"文字数: {len(st.session_state.pretest_text)}</div>",
            unsafe_allow_html=True
        )
    if st.button("次へ (フィードバック)"):
        st.session_state.step = 4

# Step 4: WCF（AIフィードバック生成）
elif st.session_state.step == 4:
    st.subheader("フィードバック")
    if st.session_state.wcf_text == "":
        with st.spinner("フィードバックを生成中..."):
            try:
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[
                        {"role": "system", "content": "Rewrite this writing as English native speakers wrote and keep the meaning of the writing as same as possible."},
                        {"role": "user", "content": st.session_state.pretest_text}
                    ],
                    temperature=0.3
                )
                st.session_state.wcf_text = response.choices[0].message.content.strip()
                st.session_state.step = 5
                st.rerun()
            except Exception as e:
                st.error(f"エラーが発生しました: {e}")
                st.stop()
    else:
        st.session_state.step = 5
        st.rerun()

# Step 5: 振り返り
elif st.session_state.step == 5:
    st.subheader("振り返り")
    if st.session_state.wl_start_time is None:
        st.session_state.wl_start_time = time.time()

    colA, colB = st.columns([2, 2])
    with colA:
        st.markdown("### 指示")
        st.markdown("""
        フィードバックを参照しながら自身の英作文を読み返し、誤りを特定してください。  
        それぞれの言語形式がなぜ誤っているのか、説明してください。  
        また、フィードバックと自身の英作文を比較し、気づいたことも入力してください。  
        """)
    with colB:
        st.markdown("### 例")
        example_df = pd.DataFrame([
            {"誤り": "He go", "フィードバック": "He goes", "コード": "GR", "説明": "主語と動詞の一致の誤り"}
        ])
        st.table(example_df)
        st.markdown("コード: L=語彙, GR=文法, SP=スペル, P=句読点, O=その他")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### あなたの英作文")
        st.markdown(f"<div style='height:250px; overflow-y:auto; padding:10px; border:1px solid #ccc; border-radius:5px; background-color:white;'>{st.session_state.pretest_text.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    with col2:
        st.markdown("#### フィードバック")
        st.markdown(f"<div style='height:250px; overflow-y:auto; padding:10px; border:1px solid #ccc; border-radius:5px; background-color:white;'>{st.session_state.wcf_text.replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)
    
    st.markdown("<br>", unsafe_allow_html=True)

    with st.form("reflection_form", clear_on_submit=True):
        col1, col2, col3, col4 = st.columns([2, 2, 1, 3])
        with col1: error_input = st.text_input("誤り")
        with col2: correction_input = st.text_input("フィードバック")
        with col3: code_input = st.selectbox("コード", ["", "L", "GR", "SP", "P", "O"])
        with col4: explanation_input = st.text_area("説明", height=80)
        submitted = st.form_submit_button("➕ Add")
    if submitted and error_input.strip() and correction_input.strip() and code_input.strip():
        st.session_state["wl_entries"].append({
            "誤り": error_input,
            "フィードバック": correction_input,
            "コード": code_input,
            "説明": explanation_input
        })
    if st.session_state["wl_entries"]:
        df_wl = pd.DataFrame(st.session_state["wl_entries"])
        st.dataframe(df_wl, use_container_width=True)
    st.session_state.wl_elapsed = int(time.time() - st.session_state.wl_start_time)
    if st.button("完了"):
        st.session_state.finished = True
        st.session_state.step = 6
        st.rerun()

# Step 6: 完了ページ
elif st.session_state.step == 6:
    st.success("すべてのステップが完了しました。お疲れ様でした！")

    def generate_excel():
        df_main = pd.DataFrame({
            "名前": [st.session_state.name],
            "学籍番号": [st.session_state.student_id],
            "① Brainstorming": [st.session_state.brainstorm_text],
            "② Pre-Test": [st.session_state.pretest_text],
            "③ AI-WCF": [st.session_state.wcf_text],
            "Brainstorm(sec)": [st.session_state.brainstorm_elapsed],
            "Pre-Test(sec)": [st.session_state.pretest_elapsed],
            "Reflection(sec)": [st.session_state.wl_elapsed],
            "Pre-Test(words)": [len(st.session_state.pretest_text.split())],
        })

        out = BytesIO()
        with pd.ExcelWriter(out, engine="openpyxl") as writer:
            df_main.to_excel(writer, index=False, sheet_name="Writing Session")
            if st.session_state["wl_entries"]:
                df_reflection = pd.DataFrame(st.session_state["wl_entries"])
                df_reflection.to_excel(writer, index=False, sheet_name="Reflection")
        return out.getvalue()

    # ✅ ファイル名を「出席番号_名前.xlsx」にする
    st.download_button(
        label="結果をExcelでダウンロード",
        data=generate_excel(),
        file_name=f"{st.session_state.student_id}_{st.session_state.name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
