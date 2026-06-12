import streamlit as st
import time
from datetime import datetime
from frontend.styles import apply_custom_styles
from frontend.api_client import APIClient
import plotly.graph_objects as go
import plotly.express as px

# Set page configurations
st.set_page_config(
    page_title="RAGacadamia - AI Learning Companion",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize Styles
apply_custom_styles()

# Initialize API client
api = APIClient()

# Check Ollama connection status
ollama_status = api.check_ollama()

# Initialize session states
if "active_doc_id" not in st.session_state:
    st.session_state.active_doc_id = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = {} # doc_id -> list of messages
if "active_quiz" not in st.session_state:
    st.session_state.active_quiz = None # list of questions
if "active_quiz_doc_id" not in st.session_state:
    st.session_state.active_quiz_doc_id = None
if "quiz_start_time" not in st.session_state:
    st.session_state.quiz_start_time = None
if "quiz_results" not in st.session_state:
    st.session_state.quiz_results = None

# Sidebar Layout
with st.sidebar:
    st.markdown('<div class="main-title" style="font-size: 1.8rem; text-align: center; margin-bottom: 1rem;">🎓 RAGacadamia</div>', unsafe_allow_html=True)
    st.markdown('<div style="text-align: center; color: #9CA3AF; font-size: 0.9rem; margin-bottom: 1.5rem;">AI-Powered RAG Study Companion</div>', unsafe_allow_html=True)
    
    # Ollama Connection Badge
    if ollama_status == "connected":
        st.markdown(
            '<div style="background: rgba(16, 185, 129, 0.1); border: 1px solid #10B981; border-radius: 20px; padding: 0.3rem 0.8rem; text-align: center; margin-bottom: 1.5rem; color: #34D399; font-size: 0.85rem; font-weight: 600;">● Ollama: Connected (llama3)</div>', 
            unsafe_allow_html=True
        )
    else:
        st.markdown(
            '<div style="background: rgba(239, 68, 68, 0.1); border: 1px solid #EF4444; border-radius: 20px; padding: 0.3rem 0.8rem; text-align: center; margin-bottom: 1.5rem; color: #F87171; font-size: 0.85rem; font-weight: 600;">● Ollama: Disconnected</div>', 
            unsafe_allow_html=True
        )
        st.error("Ollama service not detected at http://localhost:11434. Please launch Ollama and pull 'llama3' and 'nomic-embed-text'.")

    # Fetch and select active document
    try:
        documents = api.get_documents()
    except Exception as e:
        st.error(f"Failed to fetch documents: {str(e)}")
        documents = []

    st.markdown('<div class="section-header" style="font-size: 1.1rem; margin-top: 0.5rem;">Select Study Document</div>', unsafe_allow_html=True)
    if documents:
        # Create option labels mapping doc_id to name and status
        options_labels = []
        doc_label_to_id = {}
        doc_status_map = {}
        
        for doc in documents:
            name = doc["filename"]
            status = doc.get("status", "completed")
            
            if status == "processing":
                lbl = f"⏳ {name} (Indexing...)"
            elif status == "failed":
                lbl = f"❌ {name} (Failed)"
            else:
                lbl = name
                
            options_labels.append(lbl)
            doc_label_to_id[lbl] = doc["id"]
            doc_status_map[doc["id"]] = status
            
        selected_label = st.selectbox(
            "Select Document", 
            options=options_labels, 
            label_visibility="collapsed"
        )
        st.session_state.active_doc_id = doc_label_to_id[selected_label]
        st.session_state.active_doc_status = doc_status_map[st.session_state.active_doc_id]
    else:
        st.selectbox("Select Document", options=["No documents uploaded"], disabled=True, label_visibility="collapsed")
        st.session_state.active_doc_id = None
        st.session_state.active_doc_status = None
        st.markdown(
            '<div class="info-card" style="font-size: 0.85rem; padding: 0.75rem;">Upload a PDF in the chat tab to begin!</div>', 
            unsafe_allow_html=True
        )

    # Navigation menu
    st.markdown('<div class="section-header" style="font-size: 1.1rem; margin-top: 1rem;">Navigation</div>', unsafe_allow_html=True)
    menu_selection = st.radio(
        "Navigation",
        options=["📚 Study Chat (RAG)", "✏️ Quiz Zone", "📊 Progress Analytics", "🗺️ Personalized Roadmap", "📓 Study Notebook"],
        label_visibility="collapsed"
    )

# Render Selected Screen
if menu_selection == "📚 Study Chat (RAG)":
    st.markdown('<h1 class="main-title">📚 Study Chat</h1>', unsafe_allow_html=True)
    st.markdown("Upload a textbook or paper, then ask concepts directly from your reading material.")
    
    # Upload Layout
    with st.expander("➕ Upload New PDF Document", expanded=(st.session_state.active_doc_id is None)):
        uploaded_file = st.file_uploader("Upload PDF File", type=["pdf"])
        if uploaded_file is not None:
            if st.button("Process Document"):
                with st.spinner("Extracting text and building vector database (Chroma)..."):
                    try:
                        res = api.upload_pdf(uploaded_file.name, uploaded_file.read())
                        st.success(f"Success! '{uploaded_file.name}' processed into {res['chunks_count']} chunks.")
                        time.sleep(1.5)
                        st.rerun()
                    except Exception as e:
                        st.error(f"Parsing Failed: {str(e)}")

    if st.session_state.active_doc_id:
        doc_id = st.session_state.active_doc_id
        doc_status = st.session_state.get("active_doc_status", "completed")
        
        if doc_status == "processing":
            st.markdown('<div class="info-card">⏳ <b>Document Indexing in Progress...</b><br/>We are currently generating vector embeddings and AI summaries in the background. This typically takes 15-40 seconds. Chat will be unlocked once complete.</div>', unsafe_allow_html=True)
            if st.button("🔄 Refresh Status", key="refresh_chat"):
                st.rerun()
            st.stop()
        elif doc_status == "failed":
            st.markdown('<div class="info-card" style="border-left-color: #EF4444; background: rgba(239, 68, 68, 0.05); color:#F87171;">❌ <b>Indexing Failed</b><br/>The backend worker failed to index this document. Please check your local Ollama connection and try re-uploading the file.</div>', unsafe_allow_html=True)
            st.stop()

        # Load chat history
        if doc_id not in st.session_state.chat_history:
            st.session_state.chat_history[doc_id] = []
            
        chat_list = st.session_state.chat_history[doc_id]

        # Display Chat Bubbles
        st.markdown('<div class="chat-container">', unsafe_allow_html=True)
        for msg in chat_list:
            if msg["role"] == "user":
                st.markdown(f'<div class="user-bubble">{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="ai-bubble">{msg["content"]}</div>', unsafe_allow_html=True)
                
                # Render sources under AI response if present
                if "sources" in msg and msg["sources"]:
                    with st.expander("🔍 Citations & Source Chunks", expanded=False):
                        for idx, src in enumerate(msg["sources"]):
                            st.markdown(
                                f"<div style='border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 0.5rem; margin-bottom: 0.5rem; font-size: 0.85rem;'>"
                                f"<b>Source {idx+1} ({src['page_label']}):</b><br/>"
                                f"<i>\"{src['text_snippet']}\"</i>"
                                f"</div>", 
                                unsafe_allow_html=True
                            )
        st.markdown('</div>', unsafe_allow_html=True)

        # Input box
        with st.form("chat_form", clear_on_submit=True):
            user_input = st.text_input("Ask a question about the active document:")
            submit_chat = st.form_submit_button("Send Query")
            
            if submit_chat and user_input:
                # Append user prompt
                chat_list.append({"role": "user", "content": user_input})
                
                # Fetch answer from RAG api
                with st.spinner("Searching document context & generating grounded answer..."):
                    try:
                        res = api.chat_with_pdf(doc_id, user_input)
                        chat_list.append({
                            "role": "assistant", 
                            "content": res["answer"], 
                            "sources": res["sources"]
                        })
                    except Exception as e:
                        chat_list.append({
                            "role": "assistant", 
                            "content": f"⚠️ Error generating answer: {str(e)}", 
                            "sources": []
                        })
                st.rerun()
    else:
        st.info("Please select or upload a study document in the sidebar to begin chatting.")

elif menu_selection == "✏️ Quiz Zone":
    st.markdown('<h1 class="main-title">✏️ Quiz Zone</h1>', unsafe_allow_html=True)
    st.markdown("Test your recall! Quizzes are dynamically generated from chunks of the selected PDF.")

    if not st.session_state.active_doc_id:
        st.info("Please select or upload a document in the sidebar first.")
    else:
        doc_id = st.session_state.active_doc_id
        doc_status = st.session_state.get("active_doc_status", "completed")
        
        if doc_status == "processing":
            st.markdown('<div class="info-card">⏳ <b>Quiz Disabled during Indexing</b><br/>We are currently compiling this document in the background. Quizzes will unlock as soon as embeddings are fully built.</div>', unsafe_allow_html=True)
            if st.button("🔄 Refresh Status", key="refresh_quiz"):
                st.rerun()
            st.stop()
        elif doc_status == "failed":
            st.markdown('<div class="info-card" style="border-left-color: #EF4444; background: rgba(239, 68, 68, 0.05); color:#F87171;">❌ <b>Indexing Failed</b><br/>Unable to generate quiz because this document failed to parse. Please re-upload.</div>', unsafe_allow_html=True)
            st.stop()
            
        # Generation configuration
        st.markdown('<div class="glass-card">', unsafe_allow_html=True)
        col1, col2 = st.columns([3, 1])
        with col1:
            q_count = st.slider("Number of Quiz Questions", min_value=3, max_value=10, value=5)
        with col2:
            st.write("")
            st.write("")
            generate_btn = st.button("Generate Quiz")
        st.markdown('</div>', unsafe_allow_html=True)

        if generate_btn:
            with st.spinner("Generating conceptual quiz questions via LLM..."):
                try:
                    res = api.generate_quiz(doc_id, count=q_count)
                    st.session_state.active_quiz = res["questions"]
                    st.session_state.active_quiz_doc_id = doc_id
                    st.session_state.quiz_start_time = time.time()
                    st.session_state.quiz_results = None
                except Exception as e:
                    st.error(f"Generation Failed: {str(e)}")

        # Render Active Quiz
        if st.session_state.active_quiz and st.session_state.active_quiz_doc_id == doc_id:
            questions = st.session_state.active_quiz
            
            st.markdown('<div class="highlight-card"><b>📝 Quiz Mode</b> | Complete all questions below. Your answers will be graded by the AI.</div>', unsafe_allow_html=True)
            
            user_answers = {}
            
            with st.form("quiz_submission_form"):
                for idx, q in enumerate(questions):
                    st.markdown(f"### Q{idx+1}. {q['question_text']}")
                    st.markdown(f"<span class='source-tag'>Concept: {q['topic']}</span> <span class='source-tag'>{q['page_label']}</span>", unsafe_allow_html=True)
                    
                    if q["question_type"] == "mcq":
                        user_answers[q["id"]] = st.radio(
                            "Select Option:", 
                            options=q["options"], 
                            key=f"q_ans_{q['id']}"
                        )
                    else:
                        user_answers[q["id"]] = st.text_area(
                            "Type your answer:", 
                            key=f"q_ans_{q['id']}", 
                            placeholder="Write a clear summary or definition..."
                        )
                    st.markdown("<hr style='border-top:1px solid rgba(255,255,255,0.05)'/>", unsafe_allow_html=True)
                
                submit_quiz = st.form_submit_button("Submit Quiz Answers")
                
                if submit_quiz:
                    # Calculate time spent
                    time_spent = 0
                    if st.session_state.quiz_start_time:
                        time_spent = int(time.time() - st.session_state.quiz_start_time)
                        
                    # Format submission
                    submission = [
                        {
                            "question_id": q_id,
                            "user_answer": ans,
                            "time_spent": time_spent // len(questions)  # Distribute time spent
                        }
                        for q_id, ans in user_answers.items()
                    ]
                    
                    with st.spinner("AI is grading your quiz..."):
                        try:
                            grade_res = api.submit_quiz(submission)
                            st.session_state.quiz_results = grade_res["results"]
                            st.session_state.active_quiz = None  # Clear active quiz
                            st.session_state.quiz_start_time = None
                        except Exception as e:
                            st.error(f"Grading Failure: {str(e)}")
                            
        # Render Quiz Results
        if st.session_state.quiz_results:
            results = st.session_state.quiz_results
            total_qs = len(results)
            correct_qs = sum(1 for r in results if r["is_correct"])
            score_percentage = (correct_qs / total_qs) * 100 if total_qs > 0 else 0
            
            st.markdown(f"## Quiz Results Summary: {correct_qs}/{total_qs} Correct ({score_percentage:.1f}%)")
            
            if score_percentage >= 70.0:
                st.markdown(f'<div class="success-card"><b>Excellent work!</b> You scored {score_percentage:.1f}%. Keep it up!</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="info-card"><b>Review Recommended:</b> You scored {score_percentage:.1f}%. Visit the Roadmap and Notebook tabs to practice weak topics.</div>', unsafe_allow_html=True)

            for idx, r in enumerate(results):
                q_type = "MCQ" if r["question_type"] == "mcq" else "Short Answer"
                correct_indicator = "✅ Correct" if r["is_correct"] else "❌ Incorrect"
                indicator_color = "#34D399" if r["is_correct"] else "#F87171"
                
                st.markdown(
                    f"""
                    <div class="glass-card">
                        <div style="display:flex; justify-content:space-between; margin-bottom: 0.5rem;">
                            <b>Question {idx+1} ({q_type})</b>
                            <span style="color: {indicator_color}; font-weight:600;">{correct_indicator} (Score: {r['score']:.1f})</span>
                        </div>
                        <p style="font-size:1.05rem;">{r['question_text']}</p>
                        <p style="font-size:0.9rem; color:#9CA3AF; margin-bottom: 0.2rem;"><b>Your Answer:</b> {r['user_answer']}</p>
                        <p style="font-size:0.9rem; color:#A5B4FC; margin-bottom: 0.5rem;"><b>Correct Reference Answer:</b> {r['correct_answer']}</p>
                        <div style="background: rgba(255,255,255,0.03); padding:0.8rem; border-radius:6px; font-size:0.9rem;">
                            <b>AI Explanatory Feedback:</b> {r['feedback']}
                        </div>
                    </div>
                    """, 
                    unsafe_allow_html=True
                )
            
            if st.button("Close Results"):
                st.session_state.quiz_results = None
                st.rerun()

elif menu_selection == "📊 Progress Analytics":
    st.markdown('<h1 class="main-title">📊 Progress Analytics</h1>', unsafe_allow_html=True)
    st.markdown("Track your learning curve, topic mastery levels, and study times.")

    try:
        dash_data = api.get_progress_dashboard()
    except Exception as e:
        st.error(f"Dashboard analytics offline: {str(e)}")
        dash_data = None

    if dash_data:
        summary = dash_data["summary"]
        
        if summary["total_quizzes_answered"] == 0:
            st.info("No study analytics recorded yet. Navigate to the 'Quiz Zone' and submit a quiz to see dashboard stats.")
        else:
            # Metrics Row
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Answers", f"{summary['total_quizzes_answered']} Qs")
            with col2:
                st.metric("Overall Accuracy", f"{summary['overall_accuracy']}%")
            with col3:
                st.metric("Weak Areas", f"{summary['weak_areas_count']} Topics")
            with col4:
                # Time spent format: MM:SS
                total_sec = summary["total_time_spent_seconds"]
                st.metric("Time Practicing", f"{total_sec // 60}m {total_sec % 60}s")

            # Chart Rows
            st.markdown('<div class="section-header">Progress Curves</div>', unsafe_allow_html=True)
            col_left, col_right = st.columns(2)
            
            with col_left:
                # Line chart: accuracy progression
                history_df = dash_data["history"]
                if history_df:
                    attempts_num = [h["attempt_number"] for h in history_df]
                    cumulative_avgs = [h["average_score"] for h in history_df]
                    scores = [h["score"] for h in history_df]
                    
                    fig_line = go.Figure()
                    fig_line.add_trace(go.Scatter(
                        x=attempts_num, 
                        y=cumulative_avgs,
                        mode='lines+markers',
                        name='Running Avg Accuracy (%)',
                        line=dict(color='#8B5CF6', width=3),
                        marker=dict(size=8, color='#A5B4FC')
                    ))
                    fig_line.add_trace(go.Bar(
                        x=attempts_num,
                        y=scores,
                        name='Individual Score (%)',
                        marker_color='rgba(99, 102, 241, 0.2)',
                        showlegend=True
                    ))
                    
                    fig_line.update_layout(
                        title="Score Progress Over Time",
                        paper_bgcolor='rgba(0,0,0,0)',
                        plot_bgcolor='rgba(0,0,0,0)',
                        font=dict(color='#F3F4F6', family='Outfit'),
                        xaxis=dict(title="Question Submission Number", showgrid=False, color='#9CA3AF'),
                        yaxis=dict(title="Accuracy (%)", range=[0, 105], showgrid=True, gridcolor='rgba(255,255,255,0.05)', color='#9CA3AF'),
                        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                    )
                    st.plotly_chart(fig_line, use_container_width=True)
                else:
                    st.write("Progress progression lines require more quiz submissions.")

            with col_right:
                # Bar chart: Accuracy per Topic
                topic_an = dash_data["topic_analytics"]
                if topic_an:
                    topics = [t["topic"] for t in topic_an]
                    accuracies = [t["accuracy"] for t in topic_an]
                    
                    # Style colors: weak areas in crimson red, strong areas in soft green
                    colors = ['#F87171' if t["is_weak"] else '#34D399' for t in topic_an]
                    
                    fig_bar = go.Figure(go.Bar(
                        x=accuracies,
                        y=topics,
                        orientation='h',
                        marker_color=colors,
                        text=[f"{acc}%" for acc in accuracies],
                        textposition='auto',
                    ))
                    
                    fig_bar.update_layout(
                        title="Concept Accuracy Breakdown",
                        paper_bgcolor='rgba(0,0,0,0)',
                        plot_bgcolor='rgba(0,0,0,0)',
                        font=dict(color='#F3F4F6', family='Outfit'),
                        xaxis=dict(title="Accuracy (%)", range=[0, 105], showgrid=True, gridcolor='rgba(255,255,255,0.05)', color='#9CA3AF'),
                        yaxis=dict(showgrid=False, color='#9CA3AF')
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)
                else:
                    st.write("Perform quizzes to view topic competency levels.")
            
            # List Weak/Strong areas
            st.markdown('<div class="section-header">Topic Mastery Diagnosis</div>', unsafe_allow_html=True)
            col_w, col_s = st.columns(2)
            with col_w:
                st.markdown("<div style='color:#F87171; font-weight:600; margin-bottom: 0.5rem;'>⚠️ Weak Areas (Needs Improvement <70%)</div>", unsafe_allow_html=True)
                if dash_data["weak_areas"]:
                    for w in dash_data["weak_areas"]:
                        st.markdown(f"<div class='glass-card' style='border-left: 4px solid #F87171; padding: 0.75rem 1rem; margin-bottom: 0.5rem;'>{w}</div>", unsafe_allow_html=True)
                else:
                    st.success("No weak areas identified! All concepts have accuracy >= 70%.")
            with col_s:
                st.markdown("<div style='color:#34D399; font-weight:600; margin-bottom: 0.5rem;'>🚀 Strong Areas (Concepts Mastered >=70%)</div>", unsafe_allow_html=True)
                if dash_data["strong_areas"]:
                    for s in dash_data["strong_areas"]:
                        st.markdown(f"<div class='glass-card' style='border-left: 4px solid #34D399; padding: 0.75rem 1rem; margin-bottom: 0.5rem;'>{s}</div>", unsafe_allow_html=True)
                else:
                    st.write("Attempt more quizzes to prove concept mastery.")

elif menu_selection == "🗺️ Personalized Roadmap":
    st.markdown('<h1 class="main-title">🗺️ Personalized Study Roadmap</h1>', unsafe_allow_html=True)
    st.markdown("Dynamic step-by-step revision agenda compiled by AI based on your weak concepts.")

    # Fetch current roadmap
    try:
        roadmap = api.get_roadmap()
    except Exception as e:
        st.error(f"Failed to fetch roadmap: {str(e)}")
        roadmap = None

    if roadmap:
        st.markdown(f'<div class="highlight-card" style="font-size:1.05rem;">{roadmap["summary"]}</div>', unsafe_allow_html=True)
        
        # Priority warning indicator
        if roadmap["priority_topics"]:
            st.markdown(
                f'<div class="info-card">⚠️ <b>Action Items:</b> Focus first on completing the steps matching these priorities: '
                f'{", ".join([f"<b>{t}</b>" for t in roadmap["priority_topics"]])}</div>', 
                unsafe_allow_html=True
            )
            
        st.markdown('<div class="section-header">Step-by-Step Study Sequence</div>', unsafe_allow_html=True)
        for idx, step in enumerate(roadmap["roadmap_steps"]):
            status_color = "#F87171" if "Weak" in step["status"] else "#34D399"
            
            st.markdown(
                f"""
                <div class="glass-card">
                    <div style="display:flex; justify-content:space-between; border-bottom: 1px solid rgba(255,255,255,0.05); padding-bottom: 0.5rem; margin-bottom:0.75rem;">
                        <span style="font-size: 1.15rem; font-weight:600; color:#A5B4FC;">Step {step['step_number']}: {step['topic']}</span>
                        <span style="font-weight:600; color:{status_color}; font-size:0.9rem;">{step['status']} ({step['recommended_time']})</span>
                    </div>
                    <div style="margin-bottom:0.75rem;">
                        <b>Recommended Study Plan:</b>
                        <ul>
                            {"".join([f"<li>{act}</li>" for act in step['suggested_actions']])}
                        </ul>
                    </div>
                    <div style="background: rgba(99,102,241,0.06); border-radius:6px; padding:0.6rem 0.8rem; font-size:0.9rem; border-left:2px solid #8B5CF6;">
                        💡 <b>AI revision tip:</b> {step['study_tips']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )
            
        # Button to force update/regenerate roadmap
        st.markdown("<br/>", unsafe_allow_html=True)
        if st.button("🔄 Regenerate Roadmap with Latest Performance"):
            with st.spinner("AI is analyzing performance and restructuring your agenda..."):
                try:
                    api.generate_roadmap()
                    st.success("Roadmap updated successfully!")
                    time.sleep(1)
                    st.rerun()
                except Exception as e:
                    st.error(f"Re-generation Failed: {str(e)}")

elif menu_selection == "📓 Study Notebook":
    st.markdown('<h1 class="main-title">📓 Study Notebook & AI Takeaways</h1>', unsafe_allow_html=True)
    st.markdown("Read AI-generated study outlines, tips, and maintain your custom summaries in the editor.")

    # Search section
    search_q = st.text_input("🔍 Search study notes by topic keyword:", placeholder="Type a concept, topic, or keyword...")

    # Load Notebook topics
    try:
        notes = api.get_notebook_notes(search_query=search_q)
    except Exception as e:
        st.error(f"Notebook service offline: {str(e)}")
        notes = []

    if not notes:
        if st.session_state.get("active_doc_status") == "processing":
            st.markdown('<div class="info-card">⏳ <b>Notebook Summaries Generating...</b><br/>AI takeaways are compiling in the background and will appear here shortly.</div>', unsafe_allow_html=True)
            if st.button("🔄 Check Notes Status"):
                st.rerun()
        else:
            st.info("No study notebooks compiled yet. Upload and parse a PDF to auto-create topic reviews.")
    else:
        # Layout splits topics on the left and full view on the right
        col_list, col_view = st.columns([1, 2])
        
        with col_list:
            st.markdown('<div class="section-header" style="margin-top: 0;">Topic Chapters</div>', unsafe_allow_html=True)
            topic_names = [n["topic"] for n in notes]
            selected_topic = st.radio("Select Note Topic", options=topic_names, label_visibility="collapsed")
            
        with col_view:
            # Find the active note details
            active_note = next((n for n in notes if n["topic"] == selected_topic), None)
            
            if active_note:
                st.markdown(f'<div class="section-header" style="margin-top: 0; font-size:1.6rem; color:#A5B4FC;">{active_note["topic"]}</div>', unsafe_allow_html=True)
                
                # Split AI tips and User Notes side-by-side or tabs
                note_tab1, note_tab2 = st.tabs(["💡 AI Study Tips", "✏️ Edit Personal Notes"])
                
                with note_tab1:
                    st.markdown(active_note["ai_summary"])
                    
                with note_tab2:
                    st.markdown("### Make Personal Study Notes")
                    user_draft = st.text_area(
                        "Draft your notes here (auto-saved when clicking Save):",
                        value=active_note["user_notes"],
                        height=250,
                        key=f"user_draft_{active_note['topic']}",
                        label_visibility="collapsed"
                    )
                    
                    if st.button("💾 Save Personal Notes"):
                        with st.spinner("Syncing notes with database..."):
                            try:
                                api.update_user_notes(active_note["topic"], user_draft)
                                st.success("Notes saved successfully!")
                                time.sleep(1)
                                st.rerun()
                            except Exception as e:
                                st.error(f"Failed to sync notes: {str(e)}")
                                
                # Last updated text
                try:
                    updated_dt = datetime.fromisoformat(active_note["updated_at"])
                    st.markdown(f"<div style='text-align:right; font-size:0.75rem; color:#6B7280; margin-top:1.5rem;'>Last Updated: {updated_dt.strftime('%B %d, %Y at %I:%M %p')}</div>", unsafe_allow_html=True)
                except Exception:
                    pass
