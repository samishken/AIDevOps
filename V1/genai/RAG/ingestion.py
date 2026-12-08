# print("Hello, World!")
import os
import chromadb
from langchain_text_splitters import RecursiveCharacterTextSplitter

HERE = os.path.dirname(os.path.abspath(__file__))
WIKI_FOLDER = os.path.join(HERE, "..", "wiki_pages")     # the pages we load
DB_FOLDER = os.path.join(HERE, "chroma_db")              # ChromaDB saves its data here
COLLECTION_NAME = "runbookdata"                          # the orchestrator reads from this collection

splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50) # creates "chunks" of text from the pages we load
client = chromadb.PersistentClient(path=DB_FOLDER) # creates a persistent ChromaDB client that saves its data to disk
collection = client.get_or_create_collection(name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}) # gets or creates the collection

# looping through the files in the wiki folder and loading them into ChromaDB
ids = []
documents = []
metadatas = []

for file in sorted(os.listdir(WIKI_FOLDER)): # sort the files so that they are always loaded in the same order
    if not file.endswith(".md"):
        continue

    text = open(os.path.join(WIKI_FOLDER, file), encoding="utf-8").read() # read the text of the page
    title = text.splitlines()[0].lstrip("# ")            # the first line of the page is its title
    chunks = splitter.split_text(text)                   # split the text into chunks of 500 characters with 50 characters of overlap
    print(f"{file}: {len(chunks)} chunks")              # print the number of chunks created for each page

    for number, chunk in enumerate(chunks): # enumerate the chunks so that we can create unique IDs for each chunk
        ids.append(f"{file}-{number + 1}")
        documents.append(title + "\n" + chunk)           # the title in front of every chunk
        metadatas.append({"file": file, "title": title})
collection.upsert(ids=ids, documents=documents, metadatas=metadatas) # store the chunks in ChromaDB
print("Collection ready. Items inside:", collection.count())