"""Streamlit 单页界面：输入问题 -> 答案 + 命中片段（可折叠）。"""
import streamlit as st

from app.rag import answer

st.set_page_config(page_title="校园知识库问答", page_icon="📚", layout="centered")
st.title("📚 校园/岗位知识库问答")
st.caption("答案只依据本地文档生成，末尾带引用编号；知识库没有的内容会直接说没有。")

q = st.text_input("请输入问题", placeholder="例如：请假需要提前几天申请？")
k = st.slider("检索段数 k", 1, 8, 4)

if st.button("提问", type="primary") and q.strip():
    with st.spinner("检索并生成中…"):
        out = answer(q.strip(), k=k)
    st.markdown("### 回答")
    st.write(out["answer"])
    if out["sources"]:
        st.caption("来源：" + "、".join(out["sources"]))
    if out["hits"]:
        st.markdown("### 命中的原文")
        for i, h in enumerate(out["hits"], 1):
            with st.expander(f"[{i}] {h['src']} · 相似度 {h['score']}"):
                st.write(h["text"])
