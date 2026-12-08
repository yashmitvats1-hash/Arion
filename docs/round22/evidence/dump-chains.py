import sys; sys.path.insert(0,'/tmp/r22')
import tests.test_false_success_chains_round22 as C
for n in ('ch01','ch02','ch03','ch04','ch05','ch06','ch07','ch07b','ch08','ch09','ch10'):
    try:
        print(getattr(C,n)().show()); print()
    except Exception as e:
        print(n,"ERROR",type(e).__name__,e); print()
