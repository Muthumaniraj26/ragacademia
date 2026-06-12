import streamlit as st

def apply_custom_styles():
    """
    Injects custom CSS to style Streamlit for a high-end glassmorphic dark theme.
    """
    st.markdown(
        """
        <style>
        /* Import Outfit Google Font */
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&display=swap');
        
        /* Base page overrides */
        html, body, [class*="ViewCreator"] {
            font-family: 'Outfit', sans-serif;
            background-color: #0B0F19;
            color: #F3F4F6;
        }
        
        /* Main content container spacing */
        .block-container {
            padding-top: 2rem;
            padding-bottom: 2rem;
        }

        /* Glassmorphic cards */
        .glass-card {
            background: rgba(30, 41, 59, 0.45);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        }
        
        /* Interactive/Highlight cards */
        .highlight-card {
            background: linear-gradient(135deg, rgba(99, 102, 241, 0.12) 0%, rgba(139, 92, 246, 0.12) 100%);
            backdrop-filter: blur(12px);
            -webkit-backdrop-filter: blur(12px);
            border: 1px solid rgba(139, 92, 246, 0.25);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 8px 32px 0 rgba(139, 92, 246, 0.1);
        }

        /* Success & Info Card alerts */
        .info-card {
            background: rgba(59, 130, 246, 0.1);
            border-left: 4px solid #3B82F6;
            border-radius: 0 8px 8px 0;
            padding: 1rem;
            margin-bottom: 1rem;
            color: #E0F2FE;
        }
        
        .success-card {
            background: rgba(16, 185, 129, 0.1);
            border-left: 4px solid #10B981;
            border-radius: 0 8px 8px 0;
            padding: 1rem;
            margin-bottom: 1rem;
            color: #D1FAE5;
        }

        /* Custom buttons */
        div.stButton > button {
            background: linear-gradient(135deg, #6366F1 0%, #8B5CF6 100%);
            color: #FFFFFF !important;
            border: none;
            padding: 0.6rem 1.4rem;
            border-radius: 8px;
            font-weight: 600;
            font-size: 1rem;
            transition: all 0.3s ease;
            box-shadow: 0 4px 12px rgba(99, 102, 241, 0.35);
            width: auto;
        }
        
        div.stButton > button:hover {
            background: linear-gradient(135deg, #4F46E5 0%, #7C3AED 100%);
            transform: translateY(-2px);
            box-shadow: 0 6px 18px rgba(99, 102, 241, 0.5);
            color: #FFFFFF !important;
        }
        
        div.stButton > button:active {
            transform: translateY(0);
        }

        /* Secondary/plain buttons (e.g. download or skip) */
        div.stDownloadButton > button {
            background: rgba(255, 255, 255, 0.05);
            color: #E5E7EB;
            border: 1px solid rgba(255, 255, 255, 0.1);
            padding: 0.5rem 1rem;
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.2s ease;
        }
        div.stDownloadButton > button:hover {
            background: rgba(255, 255, 255, 0.1);
            border-color: rgba(255, 255, 255, 0.2);
            color: #FFFFFF;
        }

        /* Title text formatting */
        .main-title {
            font-weight: 700;
            font-size: 2.5rem;
            background: linear-gradient(135deg, #A5B4FC 0%, #C084FC 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 0.5rem;
            letter-spacing: -0.025em;
        }

        .section-header {
            font-weight: 600;
            font-size: 1.5rem;
            color: #E5E7EB;
            margin-top: 1.5rem;
            margin-bottom: 0.75rem;
            border-bottom: 1px solid rgba(255, 255, 255, 0.05);
            padding-bottom: 0.25rem;
        }

        /* Sidebar Glass Styling */
        section[data-testid="stSidebar"] {
            background-color: #090D16 !important;
            border-right: 1px solid rgba(255, 255, 255, 0.05);
        }

        /* Custom chat components */
        .chat-container {
            display: flex;
            flex-direction: column;
            margin-bottom: 1rem;
        }

        .user-bubble {
            background: #4F46E5;
            color: #FFFFFF;
            padding: 0.8rem 1.2rem;
            border-radius: 16px 16px 2px 16px;
            margin-left: 20%;
            margin-right: 2%;
            margin-bottom: 0.75rem;
            box-shadow: 0 4px 15px rgba(79, 70, 229, 0.2);
            font-size: 0.95rem;
            line-height: 1.5;
            align-self: flex-end;
            word-wrap: break-word;
        }

        .ai-bubble {
            background: rgba(30, 41, 59, 0.65);
            backdrop-filter: blur(8px);
            color: #F3F4F6;
            border: 1px solid rgba(255, 255, 255, 0.08);
            padding: 0.8rem 1.2rem;
            border-radius: 16px 16px 16px 2px;
            margin-right: 20%;
            margin-left: 2%;
            margin-bottom: 0.75rem;
            box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15);
            font-size: 0.95rem;
            line-height: 1.5;
            align-self: flex-start;
            word-wrap: break-word;
        }

        .source-tag {
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 600;
            background: rgba(99, 102, 241, 0.15);
            color: #A5B4FC;
            padding: 0.2rem 0.5rem;
            border-radius: 4px;
            border: 1px solid rgba(99, 102, 241, 0.3);
            margin-top: 0.4rem;
        }

        /* Styled list elements in markdown */
        ul {
            padding-left: 1.5rem;
        }
        
        /* Metric widget styling */
        div[data-testid="stMetricValue"] {
            font-size: 2rem !important;
            font-weight: 700 !important;
            background: linear-gradient(135deg, #FFFFFF 0%, #D1D5DB 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        
        div[data-testid="stMetricDelta"] {
            font-weight: 600 !important;
        }

        /* Text Input styling focus color */
        div[data-baseweb="input"] {
            background-color: rgba(17, 24, 39, 0.7) !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 8px !important;
            color: #F3F4F6 !important;
        }
        
        div[data-baseweb="textarea"] {
            background-color: rgba(17, 24, 39, 0.7) !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            border-radius: 8px !important;
            color: #F3F4F6 !important;
        }

        /* Hide Streamlit branding footer & header */
        #MainMenu {visibility: hidden;}
        header {visibility: hidden;}
        footer {visibility: hidden;}
        </style>
        """,
        unsafe_allow_html=True
    )
