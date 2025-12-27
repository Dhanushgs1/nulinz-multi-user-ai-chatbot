from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from langchain_community.document_loaders import TextLoader, PyPDFLoader, Docx2txtLoader
from langchain_text_splitters import CharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.llms import HuggingFaceHub
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['UPLOAD_FOLDER'] = 'uploads'

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('upload'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        new_user = User(username=username, password=password)
        db.session.add(new_user)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        file = request.files['file']
        if file:
            filename = secure_filename(file.filename)
            user_dir = os.path.join(app.config['UPLOAD_FOLDER'], str(current_user.id))
            os.makedirs(user_dir, exist_ok=True)
            filepath = os.path.join(user_dir, filename)
            file.save(filepath)
            try:
                process_file(filepath, current_user.id)
                flash('File uploaded and processed successfully')
            except Exception as e:
                flash(f'Error processing file: {str(e)}')
                os.remove(filepath)  # Remove the file if processing failed
    return render_template('upload.html')

def process_file(filepath, user_id):
    # Load document
    if filepath.endswith('.txt'):
        loader = TextLoader(filepath)
    elif filepath.endswith('.pdf'):
        loader = PyPDFLoader(filepath)
    elif filepath.endswith('.docx'):
        loader = Docx2txtLoader(filepath)
    else:
        return
    documents = loader.load()
    text_splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=0)
    texts = text_splitter.split_documents(documents)
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectorstore_path = f'vectorstores/{user_id}'
    os.makedirs(vectorstore_path, exist_ok=True)
    if os.path.exists(f'{vectorstore_path}/index.faiss'):
        vectorstore = FAISS.load_local(vectorstore_path, embeddings, allow_dangerous_deserialization=True)
        vectorstore.add_documents(texts)
    else:
        vectorstore = FAISS.from_documents(texts, embeddings)
    vectorstore.save_local(vectorstore_path)

@app.route('/qa', methods=['GET', 'POST'])
@login_required
def qa():
    answer = None
    if request.method == 'POST':
        question = request.form['question']
        vectorstore_path = f'vectorstores/{current_user.id}'
        if os.path.exists(f'{vectorstore_path}/index.faiss'):
            embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
            vectorstore = FAISS.load_local(vectorstore_path, embeddings, allow_dangerous_deserialization=True)
            retriever = vectorstore.as_retriever()
            docs = retriever.get_relevant_documents(question)
            context = "\n".join([doc.page_content for doc in docs])
            llm = HuggingFaceHub(repo_id="google/flan-t5-base", model_kwargs={"temperature": 0})
            prompt = f"Answer the question based only on the provided context. If the context does not contain the information, say 'I don't know'.\n\nContext:\n{context}\n\nQuestion: {question}\nAnswer:"
            answer = llm(prompt)
        else:
            answer = "No documents uploaded yet."
    return render_template('qa.html', answer=answer)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)