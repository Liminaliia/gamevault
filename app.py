from flask import Flask, render_template

# Создаем наш сервер
app = Flask(__name__)

# Говорим: когда пользователь заходит на главную страницу (/)...
@app.route('/')
def home():
    # ...сервер должен найти index.html в папке templates и показать его
    return render_template('index.html')

# Запускаем сервер
if __name__ == '__main__':
    app.run(debug=True)