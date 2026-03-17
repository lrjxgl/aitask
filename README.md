# aitask

老雷万能AI助手，省钱小龙虾，支持windows部署,支持命令任务，支持根据所需生成工具，支持clawhub的skills

# 安装使用

下载源码，解压。

## 后端 

可以使用conda或者venv创建python虚拟环境，先安装Miniconda. 
下载： https://www.anaconda.com/docs/main 

将.env.bak 改名为.env 
修改ai接口配置，默认使用deepseek。可以使用其它厂商。
申请地址： https://www.deepseek.com/ 

```
conda create -n aitask python=3.10
conda activate aitask
cd backend
pip install -r requirements.txt
python main.py

```

## 前端

需要先安装nodejs，下载地址：https://nodejs.org/zh-cn

```
cd front
npm run dev

```

打开网址 http://localhost:3000/



## 关于clawhub 

安装介绍 https://clawhub.ai/ 

clawhub需要使用token登录才能使用

非全部支持，暂时只支持一些比较简单的技能。
```
npx clawhub@latest install sonoscli
clawhub login --token clh_your_actual_token_here
```

## 关于需要安装软件的说明  

由于windows软件安装需要交互，所以只能手动安装。如果需要新的软件，先把软件安装完成后再创建工具或者技能。