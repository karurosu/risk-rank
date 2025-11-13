'''
Created on Nov 2, 2013

@author: karurosu
'''

import sqlite3
import math

class Report(object):
    '''
    classdocs
    '''


    def __init__(self,dbpath):
        '''
        Constructor
        '''
        self.db = sqlite3.connect(dbpath)
    
    def close(self):
        self.db.close()
        
        
    def save(self, fpath):
        print "Saving report to",fpath
        report = open(fpath, "w")
        
        #write header
        report.write("Module,Function,RiskRank,Risk\n")
        
        d = self.db.execute("SELECT SUM(RRValue) FROM Function")
        r = d.fetchone()
        del d
        
        summ = float(r[0])
        
        d = self.db.execute("SELECT m.name, f.name, f.rrvalue FROM  function f join module m on f.idmodule = m.id")
        functions = d.fetchall()
        
        n = len(functions)
        mean = summ/float(n)
        
        sumdif = 0.0
        
        for func in functions:
            rrvalue = float(func[2])
            sumdif += pow(rrvalue - mean,2)
            
        stddev = math.sqrt(sumdif/float(n))
        
        for func in functions:  
            fname = func[1]
            mname = func[0]
            rrvalue = float(func[2])
            
            v = "Medium"
            if rrvalue <= mean - (stddev):
                v = "Low"
            elif rrvalue >= mean + (stddev):
                v = "High"
            
            report.write("%s,%s,%f,%s\n" % (mname, fname, rrvalue, v))
        
        report.close()
        print "Mean:", mean, "StdDev:", stddev
        print "Done"

if __name__ == "__main__":
    db = "../calificador/RiskRankTest.sqlite"
    rep = Report(db)
    rep.save("test.csv")