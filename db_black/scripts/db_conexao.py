import psycopg2
import psycopg2.extras

class Conexao:
    _db = None

    def __init__(self, mhost, db, usr, pwd, porta="5432"):
        # Construtor padrao
        self._db = psycopg2.connect(
            host=mhost,     #localhost
            database=db,    #black-scholes-db
            user=usr,       #postgres
            password=pwd,   
            port=porta      #port 5432
        )

    # Ferramenta de Escrita 
    def manipular(self, sql, parametros=None):
        try:
            cur = self._db.cursor() #inicializa cursor para andar sob db
            cur.execute(sql, parametros) # parametros de execução, sql = string do comando SQL, parametros = informações a serem add
            self._db.commit()   # sobe a modificação
            cur.close() #finaliza porta aberta
            return True
        except Exception as e:
            print(f"Erro no banco: {e}") 
            self._db.rollback() # Em caso de erro, desfaz a transação
            return False

    # Ferramenta de Leitura
    def consultar(self, sql, parametros=None):
        rs = None
        try:
            cur = self._db.cursor(cursor_factory=psycopg2.extras.RealDictCursor) #inicializa cursor com RealDictCursor para retornar dicionarios nativos de pyhton
            cur.execute(sql, parametros) # parametros de execução, sql = string do comando SQL, parametros = informações a serem add
            rs = cur.fetchall() # graças ao RealDictCursor, retorna dicionarios
            cur.close() # finaliza porta aberta
            return rs
        except Exception as e:
            print(f"Erro na consulta: {e}")
            return None

    # Fecha execução
    def fechar(self):
        if self._db:
            self._db.close()