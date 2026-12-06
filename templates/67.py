# number=input()
# while len(number)!=1:
#     sum=0
#     for i in number:
#         sum+=int(i)
#     number=str(sum)
# print(number)
a=int(input())
b=int(input())
c=int(input())
if a-b==c or a+b==c or a*b==c or a/b==c:
    print("true")
else:
    print("false")
# ras=int(input())
# points=list(map(int,input().split()))
# print(points.index(max(points)))