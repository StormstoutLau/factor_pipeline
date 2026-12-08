# -*- coding: utf-8 -*-
"""
面板分层插补策略
结合截面和时序信息的分层插补方法
"""



try:
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler
except ImportError:
    StandardScaler = None
    PCA = None

