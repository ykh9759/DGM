# 우분투 기반 이미지를 선택합니다.
FROM ubuntu:26.04

ENV TZ=Asia/Seoul

# 패키지 업데이트 및 필요한 패키지 설치
RUN apt update
RUN apt install -y vim
RUN apt install -y net-tools
RUN apt install -y sudo
RUN apt install -y curl
RUN apt install -y telnet
RUN apt install -y init systemd
RUN apt install -y python3 python3-pip python3-venv
RUN apt install -y rdate tzdata

RUN ln -s /usr/bin/python3 /usr/bin/python

#단축명령어 
RUN ["/bin/bash", "-c", "echo alias ll=\"'ls -l'\" >> /etc/bash.bashrc"]

#sudo권한 부여
RUN ["/bin/bash", "-c", "echo 'django ALL=(ALL) NOPASSWD:ALL' >> /etc/sudoers"]

# 가상환경 생성
RUN python -m venv /opt/venv

# 이후 모든 python/pip 명령어가 가상환경 것을 쓰도록 PATH 설정
ENV PATH="/opt/venv/bin:$PATH"

RUN useradd -m doggeun
WORKDIR /home/doggeun

#소유주 및 그룹 변경
RUN chown -R doggeun:doggeun /home/doggeun

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install django
RUN django-admin startproject doggeun .

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

