#include "db/Database.h"
#include "global.h"
#include "multi_net/Router.h"

#include <fstream>

// -----------------------------------------------------------------------------

void signalHandler(int signum) {
    std::cout << "Signal (" << signum << ") received. Exiting...\n";

    // cleanup and close up stuff here

    std::exit(signum);
}

// -----------------------------------------------------------------------------

void runISPD18Flow(const boost::program_options::variables_map& vm) {
    db::setting.makeItSilent();

    Rsyn::Session session;

    // Parse options
    // required
    std::string lefFile = vm.at("lef").as<std::string>();
    std::string defFile = vm.at("def").as<std::string>();
    std::string guideFile = vm.at("guide").as<std::string>();
    db::setting.numThreads = vm.at("threads").as<int>();
    db::setting.tat = vm.at("tat").as<int>();
    db::setting.outputFile = vm.at("output").as<std::string>();
    // optional
    // multi_net
    if (vm.count("multiNetVerbose")) {
        db::setting.multiNetVerbose =
            db::VerboseLevelT::_from_string(vm.at("multiNetVerbose").as<std::string>().c_str());
    }
    if (vm.count("multiNetScheduleSortAll")) {
        db::setting.multiNetScheduleSortAll = vm.at("multiNetScheduleSortAll").as<bool>();
    }
    if (vm.count("multiNetScheduleReverse")) {
        db::setting.multiNetScheduleReverse = vm.at("multiNetScheduleReverse").as<bool>();
    }
    if (vm.count("multiNetScheduleSort")) {
        db::setting.multiNetScheduleSort = vm.at("multiNetScheduleSort").as<bool>();
    }
    if (vm.count("rrrIters")) {
        db::setting.rrrIterLimit = vm.at("rrrIters").as<int>();
    }
    if (vm.count("rrrWriteEachIter")) {
        db::setting.rrrWriteEachIter = vm.at("rrrWriteEachIter").as<bool>();
    }
    if (vm.count("microtest")) {
        db::setting.microtest = vm.at("microtest").as<bool>();
    }
    // D4 experiment: per-net GridGraph dump for CPU-vs-GPU maze-search timing.
    if (vm.count("dumpNetListFile")) {
        db::setting.dumpNetListFile = vm.at("dumpNetListFile").as<std::string>();
    }
    if (vm.count("dumpNetGraphDir")) {
        db::setting.dumpNetGraphDir = vm.at("dumpNetGraphDir").as<std::string>();
    }
    // D5 oracle net-priority experiment: one net idx (db::Net::idx) per line.
    if (vm.count("priorityNetsFile")) {
        db::setting.priorityNetsFile = vm.at("priorityNetsFile").as<std::string>();
        std::ifstream priorityIn(db::setting.priorityNetsFile);
        if (!priorityIn.good()) {
            log() << "FATAL: cannot open priorityNetsFile " << db::setting.priorityNetsFile << std::endl;
            std::abort();
        }
        int netIdx;
        while (priorityIn >> netIdx) {
            db::setting.priorityNetIdx.insert(netIdx);
        }
        log() << "Loaded " << db::setting.priorityNetIdx.size() << " priority nets from "
              << db::setting.priorityNetsFile << std::endl;
    }
    if (vm.count("priorityNetsTwoPhase")) {
        db::setting.priorityNetsTwoPhase = vm.at("priorityNetsTwoPhase").as<bool>();
    }
    // D6 congestion warm-start experiment.
    if (vm.count("dumpHistCostFile")) {
        db::setting.dumpHistCostFile = vm.at("dumpHistCostFile").as<std::string>();
    }
    if (vm.count("histWarmStartFile")) {
        db::setting.histWarmStartFile = vm.at("histWarmStartFile").as<std::string>();
    }
    // D7 GR-overflow seed experiment.
    if (vm.count("grOverflowSeed")) {
        db::setting.grOverflowSeed = vm.at("grOverflowSeed").as<bool>();
    }
    if (vm.count("grOverflowThreshold")) {
        db::setting.grOverflowThreshold = vm.at("grOverflowThreshold").as<int>();
    }
    if (vm.count("grOverflowWeight")) {
        db::setting.grOverflowWeight = vm.at("grOverflowWeight").as<double>();
    }
    if (vm.count("reportFinalUnresolvedNets")) {
        db::setting.reportFinalUnresolvedNets = vm.at("reportFinalUnresolvedNets").as<bool>();
    }
    // NN project pre-route pin dump.
    if (vm.count("dumpNetPinsFile")) {
        db::setting.dumpNetPinsFile = vm.at("dumpNetPinsFile").as<std::string>();
    }
    if (vm.count("exitAfterDumpNetPins")) {
        db::setting.exitAfterDumpNetPins = vm.at("exitAfterDumpNetPins").as<bool>();
    }
    if (vm.count("grOverflowSeedPriorityOnly")) {
        db::setting.grOverflowSeedPriorityOnly = vm.at("grOverflowSeedPriorityOnly").as<bool>();
    }
    if (vm.count("grOverflowCalibrateOnly")) {
        db::setting.grOverflowCalibrateOnly = vm.at("grOverflowCalibrateOnly").as<bool>();
    }
    if (vm.count("rrrInitVioCostDiscount")) {
        db::setting.rrrInitVioCostDiscount = vm.at("rrrInitVioCostDiscount").as<double>();
    }
    if (vm.count("rrrFadeCoeff")) {
        db::setting.rrrFadeCoeff = vm.at("rrrFadeCoeff").as<double>();
    }
    // single_net
    if (vm.count("defaultGuideExpand")) {
        db::setting.defaultGuideExpand = vm.at("defaultGuideExpand").as<int>();
    }
    if (vm.count("diffLayerGuideVioThres")) {
        db::setting.diffLayerGuideVioThres = vm.at("diffLayerGuideVioThres").as<int>();
    }
    if (vm.count("wrongWayPointDensity")) {
        db::setting.wrongWayPointDensity = vm.at("wrongWayPointDensity").as<double>();
    }
    if (vm.count("wrongWayPenaltyCoeff")) {
        db::setting.wrongWayPenaltyCoeff = vm.at("wrongWayPenaltyCoeff").as<double>();
    }
    if (vm.count("fixOpenBySST")) {
        db::setting.fixOpenBySST = vm.at("fixOpenBySST").as<bool>();
    }
    // db
    if (vm.count("dbVerbose")) {
        db::setting.dbVerbose = db::VerboseLevelT::_from_string(vm.at("dbVerbose").as<std::string>().c_str());
    }
    if (vm.count("dbUsePoorViaMapThres")) {
        db::setting.dbUsePoorViaMapThres = vm.at("dbUsePoorViaMapThres").as<int>();
    }
    if (vm.count("dbPoorWirePenaltyCoeff")) {
        db::setting.dbPoorWirePenaltyCoeff = vm.at("dbPoorWirePenaltyCoeff").as<double>();
    }
    if (vm.count("dbPoorViaPenaltyCoeff")) {
        db::setting.dbPoorViaPenaltyCoeff = vm.at("dbPoorViaPenaltyCoeff").as<double>();
    }
    if (vm.count("dbNondefaultViaPenaltyCoeff")) {
        db::setting.dbNondefaultViaPenaltyCoeff = vm.at("dbNondefaultViaPenaltyCoeff").as<double>();
    }
    if (vm.count("dbInitHistUsageForPinAccess")) {
        db::setting.dbInitHistUsageForPinAccess = vm.at("dbInitHistUsageForPinAccess").as<double>();
    }

    utils::openPhaseTimerCSV(db::setting.outputFile + ".timing.csv", db::setting.outputFile);
    utils::openNetCensusCSV(db::setting.outputFile + ".census.csv");
    utils::openGuideBoxCSV(db::setting.outputFile + ".guides.csv");
    if (!db::setting.dumpNetGraphDir.empty()) {
        utils::openNetGraphDump(db::setting.dumpNetGraphDir, db::setting.dumpNetListFile);
    }

    // Read benchmarks
    Rsyn::ISPD2018Reader reader;
    const Rsyn::Json params = {
        {"lefFile", lefFile},
        {"defFile", defFile},
        {"guideFile", guideFile},
    };
    log() << std::endl;
    if (db::setting.dbVerbose >= +db::VerboseLevelT::HIGH) {
        log() << "################################################################" << std::endl;
        log() << "Start reading benchmarks" << std::endl;
    }
    {
        utils::timer ioReadTimer;
        reader.load(params);
        utils::recordPhase(-1, "io_read", ioReadTimer.elapsed());
    }
    if (db::setting.dbVerbose >= +db::VerboseLevelT::HIGH) {
        log() << "Finish reading benchmarks" << std::endl;
        log() << "MEM: cur=" << utils::mem_use::get_current() << "MB, peak=" << utils::mem_use::get_peak() << "MB"
              << std::endl;
        log() << std::endl;
    }

    // Route
    {
        utils::timer dbInitTimer;
        database.init();
        db::setting.adapt();
        utils::recordPhase(-1, "db_init", dbInitTimer.elapsed());
    }
    if (!db::setting.dumpNetGraphDir.empty()) {
        database.writeNetGraphManifest(db::setting.dumpNetGraphDir + "/manifest.csv");
    }
    if (!db::setting.dumpNetPinsFile.empty()) {
        database.writeNetPinsCSV(db::setting.dumpNetPinsFile);
        if (db::setting.exitAfterDumpNetPins) {
            log() << "exitAfterDumpNetPins: wrote " << db::setting.dumpNetPinsFile << ", skipping routing" << std::endl;
            return;
        }
    }
    // D6: seed iter 0's hist cost from a prior run's dump, before any routing happens.
    if (!db::setting.histWarmStartFile.empty()) {
        database.loadHistCostCSV(db::setting.histWarmStartFile);
    }
    Router router;
    router.run();
    // D6: capture the router's own final congestion signal before database.clear() wipes
    // it, so a later run can warm-start from it.
    if (!db::setting.dumpHistCostFile.empty()) {
        database.writeHistCostCSV(db::setting.dumpHistCostFile);
    }
    {
        utils::timer ioWriteTimer;
        database.writeNetTopo(db::setting.outputFile + ".topo");
        database.writeRoutedGeomCSV(db::setting.outputFile + ".routedgeom.csv");
        database.clear();
        database.writeDEF(db::setting.outputFile);
        utils::recordPhase(-1, "io_write", ioWriteTimer.elapsed());
    }
    log() << "Finish writing def" << std::endl;
    log() << "MEM: cur=" << utils::mem_use::get_current() << "MB, peak=" << utils::mem_use::get_peak() << "MB"
          << std::endl;
    log() << std::endl;
}

// -----------------------------------------------------------------------------

int main(int argc, char* argv[]) {
    signal(SIGINT, signalHandler);
    signal(SIGTERM, signalHandler);

    Rsyn::Session::init();

    printlog("------------------------------------------------------------------------------");
    printlog("                    ISPD 2019 - Detailed Routing Contest                      ");
    printlog("                             Team number : 15                                 ");
    printlog("                             Team name: Dr. CU                                ");
    printlog("        Members: Gengjie Chen, Haocheng Li, Bentian Jiang, Jingsong Chen,     ");
    printlog("                 Evangeline F.Y. Young                                        ");
    printlog("        Affiliation: The Chinese University of Hong Kong                      ");
    printlog("------------------------------------------------------------------------------");

    std::cout << std::boolalpha;  // set std::boolalpha to std::cout

    try {
        using namespace boost::program_options;
        options_description desc{"Options"};
        // clang-format off
        desc.add_options()
                ("help", "Help message.")
                ("lef", value<std::string>()->required(), "Input .lef file")
                ("def", value<std::string>()->required(), "Input .def file.")
                ("guide", value<std::string>()->required(), "Input .guide file")
                ("threads", value<int>()->required(), "# of threads")
                ("tat", value<int>()->required(), "Runtime limit (sec)")
                ("output", value<std::string>()->required(), "Output file name")
                // optional
                ("multiNetVerbose", value<std::string>())
                ("multiNetScheduleSortAll", value<bool>())
                ("multiNetScheduleReverse", value<bool>())
                ("multiNetScheduleSort", value<bool>())
                ("rrrIters", value<int>())
                ("rrrWriteEachIter", value<bool>())
                ("microtest", value<bool>())
                ("dumpNetListFile", value<std::string>())
                ("dumpNetGraphDir", value<std::string>())
                ("priorityNetsFile", value<std::string>())
                ("priorityNetsTwoPhase", value<bool>())
                ("dumpHistCostFile", value<std::string>())
                ("histWarmStartFile", value<std::string>())
                ("grOverflowSeed", value<bool>())
                ("grOverflowThreshold", value<int>())
                ("grOverflowWeight", value<double>())
                ("reportFinalUnresolvedNets", value<bool>())
                ("dumpNetPinsFile", value<std::string>())
                ("exitAfterDumpNetPins", value<bool>())
                ("grOverflowSeedPriorityOnly", value<bool>())
                ("grOverflowCalibrateOnly", value<bool>())
                ("rrrInitVioCostDiscount", value<double>())
                ("rrrFadeCoeff", value<double>())
                ("defaultGuideExpand", value<int>())
                ("diffLayerGuideVioThres", value<int>())
                ("wrongWayPointDensity", value<double>())
                ("wrongWayPenaltyCoeff", value<double>())
                ("fixOpenBySST", value<bool>())
                ("dbVerbose", value<std::string>())
                ("dbUsePoorViaMapThres", value<int>())
                ("dbPoorWirePenaltyCoeff", value<double>())
                ("dbPoorViaPenaltyCoeff", value<double>())
                ("dbNondefaultViaPenaltyCoeff", value<double>())
                ("dbInitHistUsageForPinAccess", value<double>())
                ;
        // clang-format on
        variables_map vm;
        store(command_line_parser(argc, argv)
                  .options(desc)
                  .style(command_line_style::unix_style | command_line_style::allow_long_disguise)
                  .run(),
              vm);
        notify(vm);
        if (vm.count("help")) {
            std::cout << desc << std::endl;
            return 0;
        }
        for (const auto& option : desc.options()) {
            if (vm.count(option->long_name())) {
                std::string name = option->description().empty() ? option->long_name() : option->description();
                log() << std::left << std::setw(18) << name << ": ";
                const auto& value = vm.at(option->long_name()).value();
                if (auto v = boost::any_cast<double>(&value)) {
                    std::cout << *v;
                } else if (auto v = boost::any_cast<int>(&value)) {
                    std::cout << *v;
                } else if (auto v = boost::any_cast<std::string>(&value)) {
                    std::cout << *v;
                } else if (auto v = boost::any_cast<bool>(&value)) {
                    std::cout << *v;
                } else {
                    std::cout << "unresolved type";
                }
                std::cout << std::endl;
            }
        }
        runISPD18Flow(vm);
    } catch (const boost::program_options::error& e) {
        printlog(e.what());
    }

    printlog("---------------------------------------------------------------------------");
    printlog("                               Terminated...                               ");
    printlog("---------------------------------------------------------------------------");

    return 0;
}
