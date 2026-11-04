"""RAG pipeline module. Owner: Hassan.

One pipeline for both assistants; only the mode differs. Academic mode reads the student's data,
searches the bylaws with it and asks the LLM. Docs mode searches procedure documents and asks the
LLM. It has no HTTP endpoints: the chat module calls it.
"""
