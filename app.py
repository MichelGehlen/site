import html
import hashlib
import os
import secrets
import sqlite3
from http import cookies
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

DB_PATH = os.environ.get('SKATESHOP_DB', 'skateshop.db')
HOST = '0.0.0.0'
PORT = int(os.environ.get('PORT', '8000'))

PRODUCTS = [
    ('Shape Maple Pro', 'Shape profissional 8.0 com maple canadense.', 259.90),
    ('Truck Hollow 139', 'Truck leve e resistente para street e park.', 329.90),
    ('Roda Street 53mm', 'Dureza 101A para manobras técnicas.', 189.90),
    ('Tênis Vulcanized', 'Grip excelente e alta durabilidade.', 349.90),
    ('Moletom Oversized', 'Modelagem ampla com estilo skate.', 229.90),
]


def db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db_conn()
    cur = conn.cursor()
    cur.executescript('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT NOT NULL,
        price REAL NOT NULL
    );

    CREATE TABLE IF NOT EXISTS cart_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL DEFAULT 1,
        UNIQUE(user_id, product_id),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(product_id) REFERENCES products(id)
    );

    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total REAL NOT NULL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        unit_price REAL NOT NULL,
        quantity INTEGER NOT NULL,
        FOREIGN KEY(order_id) REFERENCES orders(id)
    );
    ''')
    count = cur.execute('SELECT COUNT(*) AS c FROM products').fetchone()['c']
    if count == 0:
        cur.executemany('INSERT INTO products(name, description, price) VALUES(?,?,?)', PRODUCTS)
    conn.commit()
    conn.close()


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), 120000)
    return f'{salt}${digest.hex()}'


def verify_password(password, stored):
    try:
        salt, _ = stored.split('$', 1)
    except ValueError:
        return False
    return hash_password(password, salt) == stored


def page_template(title, body, user=None, flash=''):
    auth_links = (
        '<a href="/logout">Sair</a>' if user else '<a href="/login">Entrar</a> <a href="/register">Criar conta</a>'
    )
    account_link = '<a href="/account">Minha conta</a>' if user else ''
    flash_html = f'<p class="flash">{html.escape(flash)}</p>' if flash else ''
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>{html.escape(title)}</title>
  <style>
    body{{font-family:Arial,sans-serif;background:#11131a;color:#f5f7ff;margin:0}}
    header{{padding:14px 24px;background:#181b27;display:flex;justify-content:space-between;align-items:center;gap:12px;position:sticky;top:0}}
    a{{color:#78ffd8;text-decoration:none;margin-right:12px}}
    .brand{{color:#fff;font-weight:800;font-size:20px}}
    .wrap{{max-width:980px;margin:0 auto;padding:24px}}
    .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:16px}}
    .card{{background:#1c2030;border:1px solid #2f3652;padding:14px;border-radius:10px}}
    .btn{{background:#ff4d7e;color:#fff;border:none;padding:10px 12px;border-radius:8px;cursor:pointer}}
    input{{width:100%;padding:10px;border-radius:8px;border:1px solid #3b4263;background:#131729;color:#fff;margin-bottom:10px}}
    .flash{{background:#23352a;color:#88f0b9;padding:10px;border-radius:8px}}
    table{{width:100%;border-collapse:collapse}} td,th{{padding:10px;border-bottom:1px solid #323956;text-align:left}}
  </style>
</head>
<body>
<header>
  <div><span class="brand">RODA LIVRE SHOP</span></div>
  <nav><a href="/">Produtos</a> <a href="/cart">Carrinho</a> {account_link} {auth_links}</nav>
</header>
<main class="wrap">{flash_html}{body}</main>
</body>
</html>'''


class Handler(BaseHTTPRequestHandler):
    def parse_cookies(self):
        c = cookies.SimpleCookie(self.headers.get('Cookie'))
        return {k: morsel.value for k, morsel in c.items()}

    def current_user(self):
        token = self.parse_cookies().get('session_token')
        if not token:
            return None
        conn = db_conn()
        user = conn.execute(
            'SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=?',
            (token,),
        ).fetchone()
        conn.close()
        return user

    def send_html(self, content, status=200, set_cookie=None, location=None):
        self.send_response(status)
        if location:
            self.send_header('Location', location)
        if set_cookie:
            self.send_header('Set-Cookie', set_cookie)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        if isinstance(content, str):
            content = content.encode('utf-8')
        self.wfile.write(content)

    def post_data(self):
        length = int(self.headers.get('Content-Length', '0'))
        raw = self.rfile.read(length).decode('utf-8')
        data = parse_qs(raw)
        return {k: v[0] for k, v in data.items()}

    def redirect(self, path, set_cookie=None):
        self.send_html('', status=302, location=path, set_cookie=set_cookie)

    def require_auth(self):
        user = self.current_user()
        if not user:
            self.redirect('/login')
            return None
        return user

    def do_GET(self):
        path = urlparse(self.path).path
        user = self.current_user()

        if path == '/':
            conn = db_conn()
            products = conn.execute('SELECT * FROM products ORDER BY id').fetchall()
            conn.close()
            cards = []
            for p in products:
                cards.append(f'''<article class="card"><h3>{html.escape(p['name'])}</h3>
                <p>{html.escape(p['description'])}</p>
                <p><strong>R$ {p['price']:.2f}</strong></p>
                <form method="POST" action="/cart/add">
                  <input type="hidden" name="product_id" value="{p['id']}" />
                  <input type="number" name="quantity" min="1" value="1" />
                  <button class="btn" type="submit">Adicionar ao carrinho</button>
                </form></article>''')
            body = '<h1>Skate shop completa</h1><p>Cadastre-se, faça login e compre seus produtos.</p><section class="grid">' + ''.join(cards) + '</section>'
            return self.send_html(page_template('Skate Shop', body, user=user))

        if path in ('/login', '/register'):
            title = 'Entrar' if path == '/login' else 'Criar conta'
            action = '/login' if path == '/login' else '/register'
            extra = '<input name="name" placeholder="Nome" required />' if path == '/register' else ''
            body = f'''<h1>{title}</h1><form method="POST" action="{action}">{extra}
            <input name="email" type="email" placeholder="Email" required />
            <input name="password" type="password" placeholder="Senha" required />
            <button class="btn" type="submit">{title}</button></form>'''
            return self.send_html(page_template(title, body, user=user))

        if path == '/logout':
            token = self.parse_cookies().get('session_token')
            if token:
                conn = db_conn()
                conn.execute('DELETE FROM sessions WHERE token=?', (token,))
                conn.commit()
                conn.close()
            return self.redirect('/', set_cookie='session_token=; Path=/; Max-Age=0')

        if path == '/cart':
            user = self.require_auth()
            if not user:
                return
            conn = db_conn()
            items = conn.execute('''
            SELECT c.product_id, c.quantity, p.name, p.price
            FROM cart_items c JOIN products p ON p.id=c.product_id
            WHERE c.user_id=?
            ''', (user['id'],)).fetchall()
            conn.close()
            total = sum(i['quantity'] * i['price'] for i in items)
            rows = ''.join(
                f'''<tr><td>{html.escape(i['name'])}</td><td>{i['quantity']}</td><td>R$ {i['price']:.2f}</td>
                <td><form method="POST" action="/cart/remove"><input type="hidden" name="product_id" value="{i['product_id']}" /><button class="btn">Remover</button></form></td></tr>'''
                for i in items
            ) or '<tr><td colspan="4">Seu carrinho está vazio.</td></tr>'
            body = f'''<h1>Seu carrinho</h1><table><thead><tr><th>Produto</th><th>Qtd</th><th>Preço</th><th>Ação</th></tr></thead><tbody>{rows}</tbody></table>
            <h2>Total: R$ {total:.2f}</h2>
            <form method="POST" action="/checkout"><button class="btn" type="submit">Finalizar compra</button></form>'''
            return self.send_html(page_template('Carrinho', body, user=user))

        if path == '/account':
            user = self.require_auth()
            if not user:
                return
            conn = db_conn()
            orders = conn.execute('SELECT * FROM orders WHERE user_id=? ORDER BY id DESC', (user['id'],)).fetchall()
            conn.close()
            lis = ''.join(f'<li>Pedido #{o["id"]} · R$ {o["total"]:.2f} · {o["created_at"]}</li>' for o in orders) or '<li>Nenhum pedido ainda.</li>'
            body = f'<h1>Olá, {html.escape(user["name"])}!</h1><p>Email: {html.escape(user["email"])}</p><h2>Pedidos</h2><ul>{lis}</ul>'
            return self.send_html(page_template('Minha conta', body, user=user))

        self.send_html(page_template('404', '<h1>Página não encontrada</h1>', user=user), status=404)

    def do_POST(self):
        path = urlparse(self.path).path
        data = self.post_data()

        if path == '/register':
            name = data.get('name', '').strip()
            email = data.get('email', '').strip().lower()
            password = data.get('password', '').strip()
            if not name or not email or not password:
                return self.send_html(page_template('Erro', '<p>Preencha todos os campos.</p>'))
            conn = db_conn()
            try:
                conn.execute('INSERT INTO users(name,email,password) VALUES(?,?,?)', (name, email, hash_password(password)))
                conn.commit()
            except sqlite3.IntegrityError:
                conn.close()
                return self.send_html(page_template('Erro', '<p>Email já cadastrado.</p>'))
            user_id = conn.execute('SELECT id FROM users WHERE email=?', (email,)).fetchone()['id']
            token = secrets.token_hex(24)
            conn.execute('INSERT INTO sessions(token,user_id) VALUES(?,?)', (token, user_id))
            conn.commit()
            conn.close()
            return self.redirect('/', set_cookie=f'session_token={token}; Path=/; HttpOnly')

        if path == '/login':
            email = data.get('email', '').strip().lower()
            password = data.get('password', '').strip()
            conn = db_conn()
            user = conn.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
            if not user or not verify_password(password, user['password']):
                conn.close()
                return self.send_html(page_template('Erro', '<p>Credenciais inválidas.</p>'))
            token = secrets.token_hex(24)
            conn.execute('INSERT INTO sessions(token,user_id) VALUES(?,?)', (token, user['id']))
            conn.commit()
            conn.close()
            return self.redirect('/', set_cookie=f'session_token={token}; Path=/; HttpOnly')

        if path == '/cart/add':
            user = self.current_user()
            if not user:
                return self.redirect('/login')
            product_id = int(data.get('product_id', '0'))
            quantity = max(1, int(data.get('quantity', '1')))
            conn = db_conn()
            conn.execute('''
            INSERT INTO cart_items(user_id, product_id, quantity) VALUES(?,?,?)
            ON CONFLICT(user_id, product_id) DO UPDATE SET quantity = quantity + excluded.quantity
            ''', (user['id'], product_id, quantity))
            conn.commit()
            conn.close()
            return self.redirect('/cart')

        if path == '/cart/remove':
            user = self.current_user()
            if not user:
                return self.redirect('/login')
            product_id = int(data.get('product_id', '0'))
            conn = db_conn()
            conn.execute('DELETE FROM cart_items WHERE user_id=? AND product_id=?', (user['id'], product_id))
            conn.commit()
            conn.close()
            return self.redirect('/cart')

        if path == '/checkout':
            user = self.current_user()
            if not user:
                return self.redirect('/login')
            conn = db_conn()
            items = conn.execute('''
            SELECT p.name, p.price, c.quantity FROM cart_items c
            JOIN products p ON p.id = c.product_id WHERE c.user_id=?
            ''', (user['id'],)).fetchall()
            if not items:
                conn.close()
                return self.redirect('/cart')
            total = sum(i['price'] * i['quantity'] for i in items)
            cur = conn.execute('INSERT INTO orders(user_id,total) VALUES(?,?)', (user['id'], total))
            order_id = cur.lastrowid
            for i in items:
                conn.execute(
                    'INSERT INTO order_items(order_id, product_name, unit_price, quantity) VALUES(?,?,?,?)',
                    (order_id, i['name'], i['price'], i['quantity']),
                )
            conn.execute('DELETE FROM cart_items WHERE user_id=?', (user['id'],))
            conn.commit()
            conn.close()
            return self.redirect('/account')

        self.send_html(page_template('404', '<h1>Rota não encontrada</h1>'), status=404)


if __name__ == '__main__':
    init_db()
    server = HTTPServer((HOST, PORT), Handler)
    print(f'Skate shop rodando em http://{HOST}:{PORT}')
    server.serve_forever()
