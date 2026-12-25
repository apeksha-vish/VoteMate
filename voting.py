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









connect1=sql.connect("vote.db")
querry1=connect1.cursor()
connect2=sql.connect("candidate.db")
querry2=connect2.cursor()
connect3=sql.connect("code.db")
querry3=connect3.cursor()
house_list=['yellow','red','blue','green']
length1=len(house_list)
y1=0
for x in ["voted_for_red","voted_for_blue","voted_for_green","voted_for_yellow"]:
    z="DELETE FROM {}".format(x)
    querry3.execute(z)
    connect3.commit()
    
for x in range(0,length1):
    name="candidates_for_{}".format(house_list[y1])
    z="SELECT House_Captain FROM {} WHERE House_Captain NOT LIKE 'None'".format(name)
    querry2.execute(z)
    List_captain=querry2.fetchall()
    List_captain_Final=[]
    for x in List_captain:
        for y in x:
            List_captain_Final.append(y)
    #(List_captain_Final)
    z="SELECT House_Vice_Captain FROM {} WHERE House_Vice_Captain NOT LIKE 'None'".format(name)
    querry2.execute(z)
    List_Vice_captain=querry2.fetchall()
    List_Vice_captain_Final=[]
    for x in List_Vice_captain:
        for y in x:
            List_Vice_captain_Final.append(y)
    #(List_Vice_captain_Final)

    z="DROP TABLE IF EXISTS vote_for_captain_{}".format(house_list[y1])
    querry1.execute(z)
    connect1.commit()
    z="DROP TABLE IF EXISTS vote_for_vice_captain_{}".format(house_list[y1])
    querry1.execute(z)
    connect1.commit()
    z="create table vote_for_captain_{} (none text DEFAULT 0)".format(house_list[y1])
    querry1.execute(z)
    connect1.commit()
    z="create table vote_for_vice_captain_{} (none text DEFAULT 0)".format(house_list[y1])
    querry1.execute(z)
    connect1.commit()
    length=len(List_Vice_captain_Final)
    n=0
    for x in range(0,length):
        z="ALTER TABLE vote_for_vice_captain_{} ADD {} text DEFAULT 0".format(house_list[y1],List_Vice_captain_Final[n])
        querry1.execute(z)
        connect1.commit()
        z="INSERT INTO vote_for_vice_captain_{}({}) VAlUES (0)".format(house_list[y1],List_Vice_captain_Final[n])
        querry1.execute(z)
        connect1.commit()
        n=n+1

    length=len(List_captain_Final)
    #(length)
    n=0
    for x in range(0,length):
        z="ALTER TABLE vote_for_captain_{} ADD {} text DEFAULT 0".format(house_list[y1],List_captain_Final[n])
        querry1.execute(z)
        connect1.commit()
        z="INSERT INTO vote_for_captain_{}({}) VAlUES (0)".format(house_list[y1],List_captain_Final[n])
        querry1.execute(z)
        connect1.commit()
        n=n+1
    y1=y1+1
connect=sql.connect("data.db")
querry=connect.cursor()
List=post()
for x in List:
    z="UPDATE {} SET Votes = 0".format(x)
    querry.execute(z)
    connect.commit()
connect.close()


def alt_f4(event):
    global pressed_f4
    #('Alt-F4 pressed')
    pressed_f4 = True

global vote_btn

def destroy(frame):
    frame.destroy()
def vote():
    connect=sql.connect("vote.db")
    querry=connect.cursor()
    if len(List_captain_Final)!=0 and len(List_Vice_captain_Final)!=0:
        house_captain=Captain.get()
        house_vice_captain=Vice_Captain.get()
        z="UPDATE vote_for_vice_captain_{} SET {} = {}+1 ".format(tkvarq.get(),house_vice_captain,house_vice_captain)
        querry.execute(z)
        connect.commit()
        z="UPDATE vote_for_captain_{} SET {} = {}+1 ".format(tkvarq.get(),house_captain,house_captain)
        querry.execute(z)
        connect.commit()
        sel_Captain.destroy()
        sel_Vice_Captain.destroy()
        lc.destroy()
        lvc.destroy()

    elif len(List_captain_Final)!=0:
        house_captain=Captain.get()
        z="UPDATE vote_for_captain_{} SET {} = {}+1 ".format(tkvarq.get(),house_captain,house_captain)
        querry.execute(z)
        connect.commit()
        sel_Captain.destroy()
        lc.destroy()
    elif len(List_Vice_captain_Final)!=0:
        house_vice_captain=Vice_Captain.get()
        z="UPDATE vote_for_vice_captain_{} SET {} = {}+1 ".format(tkvarq.get(),house_vice_captain,house_vice_captain)
        querry.execute(z)
        connect.commit()
        lvc.destroy()
        sel_Vice_Captain.destroy()

    else:
        pass


    
        
    List=post()
    if len(List)!=0:
        connect=sql.connect("data.db")
        querry=connect.cursor()
        candidate=[]
        
        for c in g:
            candidate.append(c.get())
        n=0  
        for x in new:
            y=candidate[n]
            z="UPDATE {} SET Votes = Votes+1 WHERE candidate_name='{}'".format(x,y)
            querry.execute(z)
            connect.commit()
            n=n+1
        connect.close()
        t="You have SUCCESSFULLY VOTED!"
        warning(t)
        code.delete(0, 'end')
        vote_btn.destroy()
        destroy(fr)
        destroy(ask)
    else:
        t="You have SUCCESSFULLY VOTED!"
        warning(t)
        code.delete(0, 'end')
        vote_btn.destroy()
        destroy(fr)
        destroy(ask)
