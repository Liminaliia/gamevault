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

from flask import Flask, render_template

app = Flask(__name__)

@app.route('/')
def home():
    return render_template('index.html')

# Заглушки — чтобы ссылки в меню не давали ошибку 404
@app.route('/catalog')
def catalog():
    return "Каталог — страница будет готова на следующем этапе"

@app.route('/about')
def about():
    return "Обо мне — страница будет готова на следующем этапе"

@app.route('/contacts')
def contacts():
    return "Контакты — страница будет готова на следующем этапе"

if __name__ == '__main__':
    app.run(debug=True)