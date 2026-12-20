"""Independent counts, layout checks and structured integer challenges on Windows."""
from math import comb
import exact10
import exact11
import exact12
import exact13
from multiset_groups import counts


def check(ok, detail):
    if not ok:
        raise ArithmeticError(detail)


def layers():
    # Add one edge at a time. A final loop creates k+1 groups (three or four
    # appearances of the newest vertex). Two appearances were already possible.
    n = groups = 0
    switches = []
    win = False
    for k in range(91):
        for j in range(1,k+2):
            n += 1
            groups += k+1 if j==k+1 else comb(k-j+2,2)+j
            products = n*n + groups + 2*(k+1)*n
            check(products==counts(n)["products"], ("groups",n))
            if (4*products < 5*n*n) != win:
                switches.append(n)
                win = not win
    check(switches==[1592,1597,1642,1658,1693,1724,1742], switches)
    print("Stage 9 sides",n,"switches",switches)


def layouts():
    total = boundary = 0
    for n in range(1,513):
        for w in range(1,514):
            # All bits mapping to this signed byte width have identical layout.
            bits = max(1,8*w-8)
            for d in (0,1,2):
                if d < 2:
                    width,k,r = exact11.layout(n,bits,bool(d))
                    check(k % (1<<d)==0, k)
                    t = k >> d
                else:
                    t = None
                if d:
                    a,b,c = exact12.layout(n,bits,d)
                    if d == 1:
                        check((a,b,c)==(width,t,r), ("different split",n,w))
                    width,t,r = a,b,c
                    k = t << d
                limit = n*t*((1<<(r-1))*(1<<d))**2
                check(width==w and k*r>8*w and 16<=r<=25, (n,w,d))
                check(limit<=2**53, ("leaf",n,w,d))
                ow = (2*k+1)*r//8
                check(n*(1<<(16*w-2)) < 1<<(8*ow-1), ("output",n,w,d))
                total += 1
                boundary += limit==2**53
    print("layout triples, equality cases",total,boundary)


def exercise(a,x,y,bits,plans):
    expected = tuple([sum(u*v for u,v in zip(row,col)) for row in a] for col in (x,y))
    total = 0
    for name,build in plans:
        plan = build(a,bits)
        try:
            check(plan(x,y)==expected,(name,len(a),bits))
            total += 2*len(a)
        finally:
            if hasattr(plan,"close"):
                plan.close()
    return total


def native():
    check(exact13.adapter(), "fast path required")
    total = 0
    for n,bits in [(32,343),(128,167),(128,327),(17,4096),(512,127)]:
        w = (bits+8)//8
        end = 1<<(8*w-1)
        for d in (1,2):
            _,t,r = exact12.layout(n,bits,d)
            # Make difference leaves add in magnitude, with space for the sign.
            half = 1<<(r-1)
            value = sum((-half if j//t in (0,3) else half-1) << (r*j)
                        for j in range((8*w-1)//r))
            x = [value]*n
            y = [(-end if i%2==0 else end-1) for i in range(n)]
            row = [end-1,-end,1,-1,0,value,-value]
            a = [x[:], y[:], [end-1]*n, [-end]*n]
            a.extend([row[(i+j)%len(row)] for j in range(n)] for i in range(n-4))
            plans = [("12",lambda a,b: exact12.prepare(a,b,d,1)),
                     ("13",lambda a,b: exact13.prepare(a,b,d,4))]
            if d==1:
                plans += [("11",exact11.prepare),("slices",lambda a,b: exact11.prepare(a,b,"slices"))]
            total += exercise(a,x,y,bits,plans)
    for n,bits in [(13,4127),(512,120),(513,120)]:
        end = 1 << (8*((bits+8)//8)-1)
        x = [end-1]*n
        y = [-end if i%2 else end-1 for i in range(n)]
        a = [x,y,[-end]*n]+[[x[i] if (i+j)%3 else -end for i in range(n)] for j in range(n-3)]
        total += exercise(a,x,y,bits,[("grouped",exact10.prepare),
                                    ("direct",lambda a,b: exact10.prepare(a,b,False))])
    print("structured scalar outputs",total)


if __name__ == "__main__":
    layers()
    layouts()
    native()
