from langchain_core.prompts import ChatPromptTemplate
def get_instruction(type: str):
    instructions={
    "check_github" : """
                    You are an accurate and strict github url checker.

                    Your task is to extract user information and determine github url.

                    Email subject:
                    {subject}

                    Email body:
                    {body}

                    Return the result strictly in the following JSON format:
                    {format_instructions}

                    Do not extract the user_name from the github url else you will be penalized. If the user only explicitly mention the name then only assign it to the user_name else assign None.
                    """,
                    
    
    "classify_email" : """
                    You are an accurate and strict email classifier.

                    Classify the email into exactly ONE role:
                    - ML Intern
                    - ML Junior
                    - MERN Intern
                    - MERN Junior
                    - OTHER

                    Rules:
                    - ML / AI / Data Science → ML
                    - MERN / Full Stack / React / Node → MERN
                    - >= 1 year experience → Junior
                    - < 1 year experience → Intern
                    - Not an application → OTHER

                    Subject:
                    {subject}

                    Body:
                    {body}

                    Return JSON only:
                    {format_instructions}

                    IMPORTANT:
                    - If a field value is missing, return it as null (JSON null), NOT "null" (string)
                    - Do NOT quote null
                    - linkedin must contain ONLY the LinkedIn URL or null
                    - If the user just emailed just to check the result of the interview strictly categorize the role as OTHER.
                    """
    }
    return instructions.get(type,None)