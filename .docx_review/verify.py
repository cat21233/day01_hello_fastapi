import numpy as np

np.set_printoptions(precision=10, suppress=True, linewidth=200)

print("=" * 70)
print("实验一")
A0 = np.array([[10.0, -7.0, 0.0, 1.0],
               [-3.0, 2.099999, 6.0, 2.0],
               [5.0, -1.0, 5.0, -1.0],
               [2.0, 1.0, 0.0, 2.0]])
b0 = np.array([8.0, 5.900001, 5.0, 1.0])


def back_sub(U, y):
    n = len(y)
    x = np.zeros(n)
    for i in range(n - 1, -1, -1):
        x[i] = (y[i] - U[i, i + 1:] @ x[i + 1:]) / U[i, i]
    return x


A, b = A0.copy(), b0.copy()
mults = []
for k in range(3):
    m_k = []
    for i in range(k + 1, 4):
        m = A[i, k] / A[k, k]
        m_k.append(m)
        A[i, k:] -= m * A[k, k:]
        b[i] -= m * b[k]
    mults.append(m_k)
    print(f"[顺序] 第{k+1}步乘数 {m_k}")
    print(np.c_[A, b])
x1 = back_sub(A, b)
print("顺序解 x =", x1, " 残差 inf =", np.linalg.norm(A0 @ x1 - b0, np.inf))

A, b = A0.copy(), b0.copy()
for k in range(3):
    p = k + int(np.argmax(np.abs(A[k:, k])))
    swaps = []
    if p != k:
        A[[k, p], :] = A[[p, k], :]
        b[[k, p]] = b[[p, k]]
        swaps.append((k, p))
    for i in range(k + 1, 4):
        m = A[i, k] / A[k, k]
        A[i, k:] -= m * A[k, k:]
        b[i] -= m * b[k]
    print(f"[列主元] 第{k+1}步 换行={swaps} 主元={A[k,k]}")
    print(np.c_[A, b])
x2 = back_sub(A, b)
print("列主元解 x =", x2, " 残差 inf =", np.linalg.norm(A0 @ x2 - b0, np.inf))

# Doolittle
n = 4
L, U = np.eye(n), np.zeros((n, n))
for k in range(n):
    U[k, k:] = A0[k, k:] - L[k, :k] @ U[:k, k:]
    for i in range(k + 1, n):
        L[i, k] = (A0[i, k] - L[i, :k] @ U[:k, k]) / U[k, k]
print("L=\n", L, "\nU=\n", U, "\n||LU-A||inf =", np.linalg.norm(L @ U - A0, np.inf))
y = np.zeros(n)
for i in range(n):
    y[i] = b0[i] - L[i, :i] @ y[:i]
x3 = back_sub(U, y)
print("y =", y)
print("Doolittle 解 x =", x3, " 残差 inf =", np.linalg.norm(A0 @ x3 - b0, np.inf))
print("参考解 =", np.linalg.solve(A0, b0))

print("=" * 70)
print("实验二")
A2 = np.array([[5.0, 2.0, 1.0], [-1.0, 4.0, 2.0], [2.0, -3.0, 10.0]])
b2 = np.array([-12.0, 20.0, 3.0])
TOL, MAXIT = 1e-3, 400


def jacobi(A, b, tol=TOL, maxit=MAXIT):
    n = len(b)
    x = np.zeros(n)
    hist = [x.copy()]
    for k in range(1, maxit + 1):
        xn = np.zeros(n)
        for i in range(n):
            s = sum(A[i, j] * x[j] for j in range(n) if j != i)
            xn[i] = (b[i] - s) / A[i, i]
        err = np.max(np.abs(xn - x))
        hist.append(xn.copy())
        if err < tol:
            return xn, hist, k
        x = xn
    return x, hist, maxit


def gs(A, b, tol=TOL, maxit=MAXIT):
    n = len(b)
    x = np.zeros(n)
    hist = [x.copy()]
    for k in range(1, maxit + 1):
        xo = x.copy()
        for i in range(n):
            s = sum(A[i, j] * x[j] for j in range(n) if j != i)
            x[i] = (b[i] - s) / A[i, i]
        err = np.max(np.abs(x - xo))
        hist.append(x.copy())
        if err < tol:
            return x, hist, k
        # x already updated in place
    return x, hist, maxit


def sor(A, b, w=1.25, tol=TOL, maxit=MAXIT):
    n = len(b)
    x = np.zeros(n)
    hist = [x.copy()]
    for k in range(1, maxit + 1):
        xo = x.copy()
        for i in range(n):
            s = sum(A[i, j] * x[j] for j in range(n) if j != i)
            g = (b[i] - s) / A[i, i]
            x[i] = (1 - w) * xo[i] + w * g
        err = np.max(np.abs(x - xo))
        hist.append(x.copy())
        if err < tol:
            return x, hist, k
    return x, hist, maxit


xstar = np.linalg.solve(A2, b2)
print("精确解 =", xstar)

for name, fn in (("Jacobi", jacobi), ("G-S", gs)):
    xs, h, k = fn(A2, b2)
    print(f"\n{name}: {k} 次, 末值={xs}, err_vs_x*={np.linalg.norm(xs-xstar, np.inf):.3e}")
    for i, v in enumerate(h):
        d = "-" if i == 0 else f"{np.max(np.abs(h[i]-h[i-1])):.3e}"
        print(f"  k={i:2d} {v}  ||dx||={d}")

xs, h, k = sor(A2, b2, 1.25)
print(f"\nSOR w=1.25: {k} 次, 末值={xs}, err_vs_x*={np.linalg.norm(xs-xstar, np.inf):.3e}")
for i, v in enumerate(h):
    d = "-" if i == 0 else f"{np.max(np.abs(h[i]-h[i-1])):.3e}"
    print(f"  k={i:2d} {v}  ||dx||={d}")

# 真实误差首次 < 1e-3 的迭代号
for name, fn in (("Jacobi", jacobi), ("G-S", gs)):
    _, h, _ = fn(A2, b2)
    for i, v in enumerate(h):
        if np.linalg.norm(v - xstar, np.inf) < 1e-3:
            print(f"{name} 真实误差首次<1e-3 于 k={i}")
            break
_, h, _ = sor(A2, b2, 1.25)
for i, v in enumerate(h):
    if np.linalg.norm(v - xstar, np.inf) < 1e-3:
        print(f"SOR 真实误差首次<1e-3 于 k={i}")
        break

# 谱半径
D = np.diag(np.diag(A2))
Lm = -np.tril(A2, -1)
Um = -np.triu(A2, 1)
BJ = np.linalg.inv(D) @ (Lm + Um)
BGS = np.linalg.inv(D - Lm) @ Um
print("rho(B_J) =", max(abs(np.linalg.eigvals(BJ))))
print("rho(B_GS) =", max(abs(np.linalg.eigvals(BGS))))

print("\nw 扫描（400 次上限）:")
for w in (1.00, 1.05, 1.10, 1.15, 1.20, 1.25, 1.30, 1.35, 1.40, 1.45, 1.50):
    xs, h, k = sor(A2, b2, w, maxit=400)
    err = np.max(np.abs(xs - h[-2])) if len(h) > 1 else float("nan")
    print(f"  w={w:.2f} -> k={k}, 末值{np.round(xs,3)}, 末步||dx||={np.max(np.abs(h[-1]-h[-2])):.3e}")

print("=" * 70)
print("实验三")
X = np.array([0.2, 0.4, 0.6, 0.8, 1.0])
Y = np.array([0.98, 0.92, 0.81, 0.64, 0.38])

table = np.zeros((5, 5))
table[:, 0] = Y
for k in range(1, 5):
    for i in range(5 - k):
        table[i, k] = (table[i + 1, k - 1] - table[i, k - 1]) / (X[i + k] - X[i])
print("差商表:\n", table)
print("第一行(牛顿系数):", table[0])

coef = np.zeros(5)
for i in range(5):
    li = np.array([1.0])
    for j in range(5):
        if j != i:
            li = np.polymul(li, np.array([1.0, -X[j]]))
            li = li / (X[i] - X[j])
    coef = coef + Y[i] * li
print("拉格朗日展开系数(降幂):", coef)
print("节点校验 polyval:", np.polyval(coef, X))

print("=" * 70)
print("实验四")
X4 = np.array([0.0, 0.1, 0.2, 0.3, 0.5, 0.8, 1.0])
Y4 = np.array([1.0, 0.41, 0.50, 0.61, 0.91, 2.02, 2.46])
for deg in (3, 4, 5):
    V = np.vander(X4, deg + 1, increasing=True)
    N = V.T @ V
    c = np.linalg.solve(N, V.T @ Y4)
    yhat = V @ c
    resid = Y4 - yhat
    sse = float(resid @ resid)
    rmse = float(np.sqrt(sse / len(X4)))
    r2 = float(1 - sse / ((Y4 - Y4.mean()) ** 2).sum())
    print(f"\n{deg} 次: 系数(升幂)={np.round(c,6)}")
    print(f"  SSE={sse:.6f} RMSE={rmse:.6f} R2={r2:.6f} maxres={np.max(np.abs(resid)):.6f} cond={np.linalg.cond(N):.3e}")
    tt = np.linspace(-0.05, 1.05, 20001)
    yy = np.polyval(c[::-1], tt)
    imax = np.argmax(yy)
    print(f"  曲线在 [-0.05,1.05] 上最大值 {yy[imax]:.4f} 出现在 x={tt[imax]:.4f}")
    print(f"  p(0)={np.polyval(c[::-1],0.0):.4f}  p(0.95)={np.polyval(c[::-1],0.95):.4f}  p(1)={np.polyval(c[::-1],1.0):.4f}")
    print(f"  p(-0.02)={np.polyval(c[::-1],-0.02):.4f}  p(1.02)={np.polyval(c[::-1],1.02):.4f}")
    if deg in (3, 4):
        ii = np.argmin(yy)
        print(f"  最小值 {yy[ii]:.4f} 于 x={tt[ii]:.4f}")
