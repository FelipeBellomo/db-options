from db_conexao import Conexao

banco = Conexao("localhost","black-scholes-db","postgres","bc123")

if banco:
    print("Conexao feita com sucesso")

# Passa o comando SQL a ser executado
sql_insert = """
            INSERT INTO teste (num,name) VALUES (%s,%s);    
            """                                 

# Recebe as variáveis a serem enviadas
dados_insert = (125,"teste")

#Chama a função da classe principal, com os parametros esperados
sent = banco.manipular(sql_insert,dados_insert)

if sent:   
    print("Enviado com Sucesso")
