MAX_MATCHES = 10          # records returned to the agent per tool call
HISTORY_TURNS = 10        # previous messages the agent can "remember"
MAX_FIELD_CHARS = 300     # trim long fields so the prompt fits the context window
CHAT_HEIGHT = 380         # px height of the scrollable message area
MAX_CV_SCAN = 100         # max CVs scanned per keyword search

# Fields that really exist on an applicant document (CV content is NOT stored as fields)
SEARCH_FIELDS = (
    "name", "email", "phone", "linkedin", "user_github", "applied_role", "task_repo",
)
DISPLAY_FIELDS = ("name", "email", "applied_role", "phone", "task_repo")

SUGGESTIONS = (
    "Who applied most recently?",
    "How many applicants per role?",
    "Who knows Python?",
)

WELCOME = (
    "Hi! I'm your recruiting assistant. Ask me about the applicants: who applied "
    "for a role, what's in someone's CV, or how many people applied. "
    "What would you like to know?"
)

AVATARS = {"user": ":material/person:", "assistant": ":material/smart_toy:"}