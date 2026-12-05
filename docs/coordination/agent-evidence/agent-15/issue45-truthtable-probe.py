import sys, os
root=sys.argv[1]
sys.path.insert(0,root); sys.path.insert(0,os.path.join(root,"tests"))
import test_agent15_optional_consistency_round4 as C
rows=[fn() for _,fn in C.CASES]
print("| Case | Task | Goal | Prog | Objective met | Episodes | required flags |")
print("|---|---|---|---|---|---|---|")
for r in rows:
    print(f"| {r.case} | {r.task} | {r.goal} | {r.progress:.2f} | {r.objective_met} | {','.join(r.episodes) or '-'} | {r.extra['required_flags']} |")
print()
for r in rows: print(r.show()); print()
