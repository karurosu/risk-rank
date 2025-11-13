'''
Created on Oct 24, 2013

@author: karurosu
'''
#A module, the most included one EVER

import testPKG
import testPKG.C.anotherone

testPKG.D.thelastmethod()

testPKG.C.anotherone()

def func1(x):
    print x
    
def func2(y):
    def func3(z):
        return z
    return func3

def func4(z):
    pass

def func47():
    pass

class MyFirstClass(object):
    def method1(self):
        pass
    def __init__(self):
        print 2
        
    def method2(self):
        def func4():
            pass
        return func4
    
    def method3(self):
        class TempClass(object):
            def methodt(self):
                pass
        
        return TempClass
    
class MySecondClass(MyFirstClass):
    def omgponies(self):
        pass
    
    def yey(self):
        pass

