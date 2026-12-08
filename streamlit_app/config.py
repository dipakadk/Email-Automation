MAX_MATCHES = 10          # records returned to the agent per tool call
HISTORY_TURNS = 6         # previous messages the agent can "remember"
MAX_FIELD_CHARS = 300     # trim long fields so the prompt fits the context window
CHAT_HEIGHT = 380         # px height of the scrollable message area

SEARCH_FIELDS = (
    "name", "email", "phone", "linkedin", "user_github", "task_repo",
    "applied_role", "experience", "skills", "project_topics", "education",
)
DISPLAY_FIELDS = ("name", "email", "applied_role", "skills", "experience", "created_at")

SUGGESTIONS = (
    "Who applied most recently?",
    "How many applicants per role?",
    "Who knows Python?",
)

WELCOME = (
    "Hi! I'm your recruiting assistant. Ask me about the applicants: who applied "
    "for a role, who has a particular skill, or how many people applied. "
    "What would you like to know?"
)

AVATARS = {"user": ":material/person:", "assistant": ":material/smart_toy:"}