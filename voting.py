import tkinter as tk
import os
from tkinter import messagebox
import sqlite3 as sql
root=tk.Tk()
l=root.winfo_screenheight()
w=root.winfo_screenwidth()
root.wm_attributes('-fullscreen', 1)
root.title("Voting Program V.1")
img=tk.PhotoImage(file="image2.png")
img2=tk.PhotoImage(file="f.png")
img3=tk.PhotoImage(file="f2.png")
root.iconbitmap('icon2.ico')
background1=tk.Label(root,image=img).place(x=0,y=0,relwidth=1,relheight=1)
def show():
    File=open("file.File","r",newline='')
    List1=[]
    for x in File:
        List1.append(x.strip('\n'))
    File.close()
    List1.pop(0)
    return(List1)
def close():
    root.destroy()
def post():
    connect=sql.connect("data.db")
    querry=connect.cursor()
    q="SELECT name FROM sqlite_master WHERE type='table';"
    querry.execute(q)
    data=querry.fetchall()
    List=[]
    for x in data:
        List.append(x[0])
    return List
    connect.close()

