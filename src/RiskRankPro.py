'''
Created on Nov 2, 2013

@author: karurosu
'''

import sys, os, shutil
from crawler.crawler import Crawler
from calificador.calificador import Ranker
from reporter.Report import Report 


if __name__ == '__main__':
    print "Risk Rank Pro 0.1"
    print
    print "Jose Luis Mazariegos Ballesteros - a01130692"
    print "Myriam Silva Pavia - a01130535"
    print "Carlos Camacho Garcia - a01132915"
    print
    
    if len(sys.argv) != 4:
        print "Usage: RiskRankPro.py sourcefolder dbname report"
        print "Do not use extensions!"
        sys.exit(0)
        
    app = sys.argv[1]
    db = sys.argv[2]+".sqlite"
    report = sys.argv[3]+".csv"
    
    print "Processing:",app, "DB:", db, "Report:", report
    print
    
    print "Creating new db"
    if os.path.exists(db):
        os.remove(db)
        
    shutil.copy("RiskRankNew.sqlite", db)
    
    print "Running crawler"
    c = Crawler(app, db)
    c.crawl()
    
    print "Running Ranker"
    ranker = Ranker(db)
    ranker.calculateRank()
    ranker.calculateRiskRank()

    print "Generating Report"
    reporter = Report(db)
    reporter.save(report)
    
    print
    print "All Done!"