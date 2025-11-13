__author__ = 'estapepe'

import sqlite3


class Ranker(object):
    def __init__(self, database):
        self.con = sqlite3.connect(database)
        
    def close(self):
        self.con.close()

    def calculateRank(self, iterations=10):
        #set initial values
        c = self.con.execute("select count(*) from Module")
        nlinks = int(c.fetchone()[0])

        N = 1.0/float(nlinks)
        PR0 = 0.15/N

        print "N:",N, "PR0:", PR0

        self.con.execute("UPDATE Module SET RRValue='%f'" % N)
        self.con.commit()

        for i in range(iterations):
            print "Iteration",i+1,
            for urlid in range(1,nlinks+1):
                pr = 0.0

                #print "URL:",urlid
                c = self.con.execute("SELECT DISTINCT IDModule FROM IncludesOnModule WHERE IDIncludeModule=%d" % urlid)

                for linkfld in c.fetchall():
                    #fetch rank
                    #print "Incoming link:",linkfld[0]
                    rc = self.con.execute("SELECT RRValue FROM Module WHERE ID=%d"% linkfld[0])

                    lrank = float(rc.fetchone()[0])


                    del rc
                    #count outbound links
                    oc = self.con.execute("SELECT count(*) FROM IncludesOnModule WHERE IDModule=%d" % linkfld[0])
                    lcount = float(oc.fetchone()[0])

                    del oc

                    pr = pr + (lrank/lcount)

                pr = PR0 + (pr * 0.85)

                del c

                #update rank
                self.con.execute("UPDATE Module SET RRValue='%f' WHERE ID=%d" % (pr, urlid))
                self.con.commit()
            print "Done"

    def calculateRiskRank(self):
        print "Calculating RR"
        c = self.con.execute("select count(*) from Module")
        documents_cardinality = int(c.fetchone()[0])
        alpha = 0.2

        c = self.con.execute("select * from Function")
        funcs = c.fetchall()
        del c
        for a_function in funcs:
            d = self.con.execute("SELECT RRValue FROM module WHERE ID =%d" % a_function[1])
            definer_module_popularity = d.fetchone()[0]
            added_up = 0
            del d
            e = self.con.execute("select * from Module")
            for current_module in e.fetchall():
                current_module_popularity = current_module[3]
                f = self.con.execute("SELECT * FROM RRFunction WHERE IDFunction="+str(a_function[0])+" AND IDModule="+str(current_module[0]))
                try:
                    frequency_of_a_function_on_current_module = f.fetchone()[3]
                except TypeError:
                    frequency_of_a_function_on_current_module = 0
                ambiguous_call_cardinality = a_function[3]
                added_up += ((current_module_popularity * frequency_of_a_function_on_current_module)+(alpha*definer_module_popularity*ambiguous_call_cardinality))
            del e
            risk_rank_of_a_function = definer_module_popularity+added_up
            self.con.execute("UPDATE Function SET RRValue='"+str(risk_rank_of_a_function)+"' WHERE ID="+str(a_function[0]))
            self.con.commit();
        print "Done"

if __name__ == '__main__':
    db = "RiskRankTestSerial.sqlite"
    ranker = Ranker(db)
    ranker.calculateRank()
    ranker.calculateRiskRank()
