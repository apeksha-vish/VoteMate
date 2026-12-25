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

def next():
    def vote_other():
        global ask
        ask=tk.Frame(root,width=800,height=l)
        background1=tk.Label(ask,image=img3).place(x=0,y=0,relwidth=1,relheight=1)
        
        if len(new)!=0:
            k=0
            candidate=[]
            for c in g:
                candidate.append(c.get())
            y=10
            for x in new:
                lab=tk.Label(ask,text="You Have selected {} for the Post of {}".format(candidate[k],x),font=("Arial Black",13),bg="grey",fg="white")
                lab.place(x=10,y="{}".format(y))
                k=k+1
                y=y+40
            if len(List_captain_Final)!=0 and len(List_Vice_captain_Final)!=0:
                info=tk.Label(ask,text="You have selected {} for the post of House Captain".format(Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info.place(x=10,y=y+40)
                info2=tk.Label(ask,text="You have selected {} for the post of House Vice Captain".format(Vice_Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info2.place(x=10,y=y+80)
            elif len(List_captain_Final)!=0:
                info=tk.Label(ask,text="You have selected {} for the post of House Captain".format(Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info.place(x=10,y=y+40)
            elif len(List_Vice_captain_Final)!=0:
                info2=tk.Label(ask,text="You have selected {} for the post of House Vice Captain".format(Vice_Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info2.place(x=10,y=y+80)
            else:
                pass
            btn3=tk.Button(ask,text="Vote",width=50,height=6,font=5,command=vote)
            btn3.place(x=150,y=500)
            btn4=tk.Button(ask,text="Back",width=50,height=6,font=5,command=lambda:destroy(ask))
            btn4.place(x=150,y=650)
            p2=(int('{}'.format(w))/2)-400
            ask.place(x='{}'.format(p2),y=0)

                
        else:
            y=10
            if len(List_captain_Final)!=0 and len(List_Vice_captain_Final)!=0:
                info=tk.Label(ask,text="You have selected {} for the post of House Captain".format(Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info.place(x=10,y=y+40)
                info2=tk.Label(ask,text="You have selected {} for the post of House Vice Captain".format(Vice_Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info2.place(x=10,y=y+80)
                btn3=tk.Button(ask,text="Vote",width=50,height=6,font=5,command=vote)
                btn3.place(x=150,y=500)
                btn4=tk.Button(ask,text="Back",width=50,height=6,font=5,command=lambda:destroy(ask))
                btn4.place(x=150,y=650)
                p2=(int('{}'.format(w))/2)-400
                ask.place(x='{}'.format(p2),y=0)
            elif len(List_captain_Final)!=0:
                info=tk.Label(ask,text="You have selected {} for the post of House Captain".format(Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info.place(x=10,y=y+40)
                btn3=tk.Button(ask,text="Vote",width=50,height=6,font=5,command=vote)
                btn3.place(x=150,y=500)
                btn4=tk.Button(ask,text="Back",width=50,height=6,font=5,command=lambda:destroy(ask))
                btn4.place(x=150,y=650)
                p2=(int('{}'.format(w))/2)-400
                ask.place(x='{}'.format(p2),y=0)
            elif len(List_Vice_captain_Final)!=0:
                info2=tk.Label(ask,text="You have selected {} for the post of House Vice Captain".format(Vice_Captain.get()),font=("Arial Black",13),bg="grey",fg="white")
                info2.place(x=10,y=y+80)
                btn3=tk.Button(ask,text="Vote",width=50,height=6,font=5,command=vote)
                btn3.place(x=150,y=500)
                btn4=tk.Button(ask,text="Back",width=50,height=6,font=5,command=lambda:destroy(ask))
                btn4.place(x=150,y=650)
                p2=(int('{}'.format(w))/2)-400
                ask.place(x='{}'.format(p2),y=0)
            else:
                t='Nothing here! please add some candidate'
                warning(t)
                
        

    global new   
    global g
    global fr
    candidate=[]
    connect=sql.connect("data.db")
    querry=connect.cursor()
    fr=tk.Frame(root,width=500,height=l)
    background3=tk.Label(fr,image=img2).place(x=0,y=0,relwidth=1,relheight=1)
    other=tk.Frame(fr,bg="Black")
    List=post()
    g=[]
    new=[]
    if len(List)!=0:
        for x in List:
            q="select candidate_name from {}".format(x)
            querry.execute(q)
            data=querry.fetchall()
            a="List_"+"{}".format(x)
            a=[]
            for y in data:
                a.append(y[0])   
            if len(a)!=0:
                label4=tk.Label(other,text="Select "+"{}".format(x),width=23,height=1,font=20,bg="Pink")
                label4.pack(fill=tk.X)   
                option_c=a
                b="{}".format(x)
                b=tk.StringVar(other)
                b.set(option_c[0])
                d="sel_"+"{}".format(x)
                d=tk.OptionMenu(other,b,*option_c)
                d.config(width=20,height=2)
                d.pack(fill=tk.X)
                g.append(b)
                label5=tk.Label(other,image=img2,width=23,height=20)
                label5.pack(fill=tk.X)
                new.append(x)
            else:
                pass
        close_btn=tk.Button(other,text="Cancel",width=20,font=10,command=lambda:destroy(fr))
        close_btn.pack(side=tk.BOTTOM,fill=tk.X)
        label7=tk.Label(other,image=img2,width=23,height=20)
        label7.pack(side=tk.BOTTOM,fill=tk.X)
        vote_btn2=tk.Button(other,text="Next",width=20,height=3,font=10,command=vote_other)
        vote_btn2.pack(side=tk.BOTTOM,fill=tk.X)
        other.place(x=140,y=10)
    else:
        vote_other()
        destroy(fr)
    
   
    
    p1=(int('{}'.format(w))/2)-250
    fr.place(x='{}'.format(p1),y=0)




