TEMPLATES = {
"MERN/Full Stack Developer Intern": {
        "subject": "MERN Intern Task",
        "body": """
Hello {first_name},<br>
Greetings from Palm Mind Technology!<br><br>

I hope this email finds you well.<br><br>

Thank you for your interest in working with us. As part of the hiring process, we request you to complete the Task before we call you for an Interview. Below is the task for the same.<br><br>

<b>Backend (Node.js + Express + MongoDB + TypeScript/JavaScript + Socket)</b><br><br>

<b>Activities:</b><br>
<ul>
<li>CRUD Operation of user with Authentication and Authorization</li>
<li>Emit event using Socket.IO</li>
<li>Save chat history in mongo</li>
<li>Show total chat counts and total users</li>
</ul>

<b>Frontend (React + TypeScript/JavaScript + Tailwindcss)</b><br><br>

<b>Activities:</b><br>
<ul>
<li><b>Listen to events (message, user join) and update UI live<b></li>
<li><b>Layout: Input box and list of messages<b></li>
</ul><br>

Note: Please push project setup in README file and there should be a .env.example file.<br><br>

Kindly submit the Task in a Github Link via this email at your earliest convenience.<br><br>

Note: Please undertake this task only <b>IF</b> (you could commit at least 1 year with us and the notice period is 2 months) if selected.<br><br>

Many Thanks & Regards<br><br>

Pratima Giri<br>
HR Manager<br>
Palm Mind Technology<br>
"""
},


"Junior MERN/Full Stack Developer": {
        "subject": "Junior MERN Developer Task",
        "body": """
Dear {first_name},<br>
Greetings from Palm Mind Technology!<br><br>

I hope this email finds you well.<br><br>

Thank you for your interest in working with us. As part of the hiring process, we request you to complete the Task before we call you for an Interview. Below is the task for the same.<br><br>

<b>Frontend (React + TypeScript / JavaScript)</b><br><br>

1. <b>Real-time messaging with Socket.IO</b><br>
<ul>
<li>Set up a <b>Socket.IO</b> client for real-time communication channel between the frontend and backend</li>
<li>Implement live <b>message sending and receiving</b> in real-time, updating the UI without page reloads</li>
</ul>

2. <b>Typing Indicator</b><br>
<ul>
<li>Display a <b>typing indicator</b> (e.g., a "User is typing..." message) when a user or agent is typing</li>
</ul>

3. <b>Unread Message Count</b><br><br>

4. <b>Live Users</b><br>
<ul>
<li>Indicate user based on the connection status through Socket.IO (Online/offline)</li>
</ul>

5. <b>Export Chat History (JSON/CSV)</b><br><br>

6. <b>Message Read/Delivered Status</b><br>
<ul>
<li>Implement a system to track whether a message is <b>delivered</b> (has been received by the recipiet) or <b>read</b> (the recipiet has opened the chat)</li>
</ul>

<b>Backend (Node.js + Express + TypeScript / JavaScript + Socket.IO)</b><br><br>

1. <b>Socket.IO for Real-time Messaging</b><br>
<ul>
<li>Set up a <b>Socket.IO server</b> on top of <b>Express</b> to handle real-time messaging between users and agents</li>
<li>Implement <b>rooms</b> for private messaging between specific users and agents</li>
</ul>

2. <b>Store Messages in MongoDB</b><br>
<ul>
<li>Use <b>Mongoose</b> to define a message schema and store all messages persistently in <b>MongoDB</b></li>
</ul>

3. <b>Use Redis for caching chat history</b><br><br>

4. <b>Message Status Updates (Read/Delivered)</b><br><br>

5. <b>Managing Support Agents</b><br>
<ul>
<li>Viewing <b>online/offline</b> status of agents</li>
<li>Assigning agents to chats (via Socket.IO room assigh=nments)</li>
</ul>

<b>Role-Based Authentication (without JWT)</b><br>
Implement a basic <b>role based authentication</b> system, where users and agents are assigned roles (e.g., <b>User</b>, <b>Agent</b>, <b>Admin</b>).<br><br>

Note: Please push project setup in README file and there should be .env.example file.<br><br>

Kindly complete the task at your earliest convenience and send us a Github link via this email.<br><br>

Note: Please undertake this task only <b>IF</b> (you could commit at least 1 year with us and the notice period is 2 months) if selected.<br><br>

Many Thanks & Regards<br><br>

Pratima Giri<br>
HR Manager<br>
Palm Mind Technology<br>
"""
    },


"ML/AI Engineer Intern": {
        "subject": "ML Intern Task",
        "body": """
Dear {applicant_name_from_cv},<br>
Greetings from Palm Mind Technology!<br><br>

I hope this email finds you well.<br><br>

Thank you for your interest in working with us. As part of the hiring process, we request you to<br>
complete the Task before we call you for an Interview. Below is the task for the same.<br><br>

Build a <b>backend</b> with <b>two REST APIs</b> using FastAPI (or similar):<br><br>

1. <b>Document Ingestion API</b><br>
<ul>
<li>Upload .pdf or .txt files</li>
<li>Extract text</li>
<li>Apply <b>two chunking strategies</b> (selectable)</li>
<li>Generate embeddings & store in <b>Pinecone/Qdrant/Weaviate/Milvus</b></li>
<li>Save metadata in SQL/NoSQL DB</li>
</ul>

2. <b>Conversational RAG API</b><br>
<ul>
<li>Custom RAG (no RetrievalQAChain)</li>
<li>Use <b>Redis for chat memory</b></li>
<li>Handle <b>multi-turn queries</b></li>
<li>Support <b>interview booking</b> (name, email, date, time)</li>
<li>Store booking info</li>
</ul>

<b>Constraints:</b><br>
<ul>
<li>No FAISS/Chroma, no UI, no RetrievalQAChain clean modular code following industry standards for typing and annotations</li>
</ul>

Kindly submit the Task in a Github Link via this email at your earliest convenience.<br><br>

Note: Please undertake this task only <b>IF</b> (you could commit at least 1 year with us and the notice period is 2 months) if selected.<br><br>

Many Thanks & Regards<br><br>

Pratima Giri<br>
HR Manager<br>
Palm Mind Technology<br>
"""
},


"Junior ML/AI Engineer": {
"subject": "Junior AI Engineer Task",
"body": """
Dear {first_name},<br>
Greetings from Palm Mind Technology!<br><br>

I hope this email finds you well.<br><br>

As part of our hiring process, we assign a short task to assess candidates' skills before<br>
proceeding to the interview stage. Please find the task details below.<br><br>

Create a backend system with two RESTful APIs using FastAPI (recommended) or any equivalent<br>
web framework. The first API should handle file uploads (.pdf or .txt), extract and chunk the<br>
text using either recursive, semantic, or optionally custom chunking logic, generate embeddings<br>
of your choice, and store them in a vector database (Pinecone, Qdrant, Weaviate, or Milvus — FAISS and Chroma are not allowed).<br>
All metadata (e.g., file name, chunking method, embedding model used) should be saved in a relational or NoSQL database of your choice.<br>
Include a brief findings report comparing the effectiveness of different chunking strategies and embedding models based on retrieval accuracy and latency.<br><br>

The second API should implement a RAG-based agentic system using LangChain or LangGraph<br>
and must not use the RetrievalQA chain. The agent should reason through tools to answer user<br>
queries, utilizing a memory layer (Redis or any other production-grade option) to preserve<br>
conversational context. Additionally, implement an interview booking process that captures full<br>
name, email, date, and time, sends a confirmation email, and stores the booking information in your chosen database.<br>
Compare two different similarity search algorithms supported by your selected vector DB and include findings on which worked better.<br><br>

Note: No UI is required; Streamlit or any frontend interface must not be used. Focus on clean,<br>
modular backend code suitable for production environments. No FAISS/Chroma, no UI, no RetrievalQAChain clean modular code following industry standards for typing and annotations.<br><br>

Kindly submit the Task in a Github Link at your earliest convenience.<br><br>

Note: Please undertake this task only <b>IF</b> (you can commit at least 1 year with us and the notice period is 2 months) if selected.<br><br>

Many Thanks & Regards<br>

Pratima Giri<br>
HR Manager<br>
Palm Mind Technology<br>
"""
    },


"no_attachment": {
"subject": "Incomplete Application",
        "body": """
Dear {first_name},<br>
Greetings from Palm Mind Technology!<br><br>

It appears that the attachment was not included in the previous mail. Could you please resend it.<br><br>

Many Thanks & Regards<br><br>

<strong>Pratima Giri</strong><br>
HR Manager<br>
Palm Mind Technology<br>
"""
    },


"no_contact_number": {
        "subject": "Incomplete Application",
        "body": """
Dear {first_name}, Greetings from Palm Mind Technology!<br><br>

It appears that you have not included contact number in your CV/Resume. Could you please include it and resend document.<br><br>

Many Thanks & Regards<br>

<strong>Pratima Giri</strong><br>
HR Manager<br>
Palm Mind Technology<br>
"""
}

}