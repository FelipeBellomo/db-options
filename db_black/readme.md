# Docker Installation:

1. Install initial dependencies and add Docker's official GPG key
    sudo apt update
    sudo apt install gnome-terminal ca-certificates curl
    sudo install -m 0755 -d /etc/apt/keyrings
    sudo curl -fsSL [https://download.docker.com/linux/debian/gpg](https://download.docker.com/linux/debian/gpg) -o /etc/apt/keyrings/docker.asc
    sudo chmod a+r /etc/apt/keyrings/docker.asc

2. Add the repository to Apt sources

    sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
    Types: deb
    URIs: [https://download.docker.com/linux/debian](https://download.docker.com/linux/debian)
    Suites: $(. /etc/os-release && echo "\$VERSION_CODENAME")
    Components: stable
    Signed-By: /etc/apt/keyrings/docker.asc
    EOF

3. Update packages and install Docker Engine
    sudo apt update
    sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# (Optional) Docker Desktop installation if you have already downloaded the .deb package
     sudo apt-get install ./docker-desktop-amd64.deb

# DBeaver Installation:
    sudo wget -q -O - [https://dbeaver.io/debs/dbeaver.gpg.key](https://dbeaver.io/debs/dbeaver.gpg.key) | sudo gpg --dearmor -o /usr/share/keyrings/dbeaver.gpg.key
    echo "deb [signed-by=/usr/share/keyrings/dbeaver.gpg.key] [https://dbeaver.io/debs/dbeaver-ce](https://dbeaver.io/debs/dbeaver-ce) /" | sudo tee /etc/apt/sources.list.d/dbeaver.list
    sudo apt-get update && sudo apt-get install dbeaver-ce

# Spinning up the Infrastructure (Database):
    docker compose up -d

# Python Environment Setup:
4. Creates the 'venv' directory
    python3 -m venv venv

5. Activates the environment on Linux/Mac
    source venv/bin/activate

# Install Dependencies and Run:
6. Installs the PostgreSQL connector
    pip install psycopg2-binary


Versao Linux:
    cat /etc/os-release