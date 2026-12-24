from sqlalchemy.engine import URL
from app.database import engine_for,engine

def test_mysql_url_object_can_create_engine_without_connecting():
    url=URL.create('mysql+pymysql',username='test',password='synthetic@:/password',host='localhost',database='test')
    instance=engine_for(url)
    assert instance.dialect.name=='mysql'
    assert instance.url.password=='synthetic@:/password'
    instance.dispose()

def test_runtime_mysql_configuration_builds_engine(monkeypatch):
    monkeypatch.delenv('APP_TEST_SQLITE_URL',raising=False)
    monkeypatch.setenv('MYSQL_PASSWORD','synthetic-test-password')
    instance=engine()
    assert instance.dialect.name=='mysql'
    instance.dispose()
