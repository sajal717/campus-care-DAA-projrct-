import os
import tempfile
import pytest

@pytest.fixture()
def app_instance():
    db_fd, db_path = tempfile.mkstemp(suffix='.db')
    os.close(db_fd)
    os.environ['DATABASE_URL'] = 'sqlite:///' + db_path.replace('\\','/')
    os.environ['SECRET_KEY'] = 'test-secret'
    # reload config by reimporting? easier to import after env set
    from campuscare import create_app, db
    app = create_app()
    app.config.update(TESTING=True)
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()
    try:
        os.remove(db_path)
    except Exception:
        pass

@pytest.fixture()
def client(app_instance):
    return app_instance.test_client()

def login(client, email, password):
    return client.post('/login', data={'email': email, 'password': password}, follow_redirects=True)
