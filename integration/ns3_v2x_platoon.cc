// ns3_v2x_platoon.cc — Discrete-event ns-3.46 IEEE 802.11p (5.9 GHz, 10 MHz OCB)
// V2X safety beacon simulation for an 8-vehicle platoon with competing highway V2X traffic.
// Uses YansWifiPhy + LogDistance (5.9 GHz) + Nakagami multipath fading + CSMA/CA EDCA MAC.

#include "ns3/applications-module.h"
#include "ns3/core-module.h"
#include "ns3/internet-module.h"
#include "ns3/mobility-module.h"
#include "ns3/network-module.h"
#include "ns3/propagation-module.h"
#include "ns3/wifi-module.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

using namespace ns3;

namespace {

struct RxRecord {
    uint32_t src;
    uint32_t dst;
    uint32_t seq;
    double txTime;
    double rxTime;
};

struct BeaconTag : public Tag {
    uint32_t src{0};
    uint32_t seq{0};
    double txTime{0.0};

    static TypeId GetTypeId() {
        static TypeId tid = TypeId("cyberadapt::BeaconTag")
            .SetParent<Tag>()
            .AddConstructor<BeaconTag>();
        return tid;
    }
    TypeId GetInstanceTypeId() const override { return GetTypeId(); }
    uint32_t GetSerializedSize() const override { return 16; }
    void Serialize(TagBuffer i) const override {
        i.WriteU32(src);
        i.WriteU32(seq);
        i.WriteDouble(txTime);
    }
    void Deserialize(TagBuffer i) override {
        src = i.ReadU32();
        seq = i.ReadU32();
        txTime = i.ReadDouble();
    }
    void Print(std::ostream& os) const override {
        os << "src=" << src << " seq=" << seq << " tx=" << txTime;
    }
};

constexpr uint32_t kPlatoonN = 8;
constexpr uint16_t kPort = 4200;

std::vector<Ptr<Socket>> g_sendSocks;
std::vector<uint32_t> g_seq;
std::map<uint64_t, RxRecord> g_rxMap; // key = ((uint64_t)dst << 32) | seq
std::vector<double> g_txTimes[kPlatoonN];
Ptr<UniformRandomVariable> g_jitterRv;
double g_simTime = 100.0;
uint32_t g_pktBytes = 450;

inline uint64_t MakeKey(uint32_t dst, uint32_t seq) {
    return (static_cast<uint64_t>(dst) << 32) | static_cast<uint64_t>(seq);
}

void ReceiveBeacon(uint32_t nodeId, Ptr<Socket> sock) {
    Ptr<Packet> pkt;
    Address from;
    while ((pkt = sock->RecvFrom(from))) {
        BeaconTag tag;
        if (!pkt->PeekPacketTag(tag)) {
            continue;
        }
        // Only log predecessor i -> follower i+1 platoon safety links
        if (tag.src + 1 == nodeId && nodeId < kPlatoonN) {
            double rxT = Simulator::Now().GetSeconds();
            uint64_t k = MakeKey(nodeId, tag.seq);
            if (g_rxMap.find(k) == g_rxMap.end()) {
                g_rxMap[k] = RxRecord{tag.src, nodeId, tag.seq, tag.txTime, rxT};
            }
        }
    }
}

void SendPlatoonBeacon(uint32_t src, uint32_t seqIdx) {
    if (Simulator::Now().GetSeconds() >= g_simTime - 0.05) {
        return;
    }
    Ptr<Packet> pkt = Create<Packet>(g_pktBytes);
    BeaconTag tag;
    tag.src = src;
    tag.seq = seqIdx;
    tag.txTime = Simulator::Now().GetSeconds();
    pkt->AddPacketTag(tag);
    if (src < kPlatoonN - 1 && seqIdx == g_txTimes[src].size()) {
        g_txTimes[src].push_back(tag.txTime);
    }
    g_sendSocks[src]->SendTo(pkt, 0, InetSocketAddress(Ipv4Address("255.255.255.255"), kPort));
}

void SendBackgroundNoise(uint32_t idx, Ptr<Socket> sock) {
    if (Simulator::Now().GetSeconds() >= g_simTime - 0.05) {
        return;
    }
    Ptr<Packet> pkt = Create<Packet>(g_pktBytes);
    sock->SendTo(pkt, 0, InetSocketAddress(Ipv4Address("255.255.255.255"), kPort));
    double nextGap = 0.1 + g_jitterRv->GetValue(-0.008, 0.008);
    Simulator::Schedule(Seconds(std::max(0.02, nextGap)), &SendBackgroundNoise, idx, sock);
}

} // namespace

int main(int argc, char* argv[]) {
    uint32_t seed = 1;
    uint32_t nBg = 0;
    double simTime = 100.0;
    double pathExp = 2.7;
    double nakagamiM = 1.5;
    double txPowerDbm = 20.0;
    double spacing = 15.4;
    double speed = 14.0;
    std::string traceOut = "";

    CommandLine cmd;
    cmd.AddValue("seed", "Random seed", seed);
    cmd.AddValue("nbg", "Competing 10 Hz V2X neighbors", nBg);
    cmd.AddValue("time", "Simulation horizon (s)", simTime);
    cmd.AddValue("exp", "Log-distance exponent", pathExp);
    cmd.AddValue("nakM", "Nakagami-m fading shape", nakagamiM);
    cmd.AddValue("txPower", "TX power (dBm)", txPowerDbm);
    cmd.AddValue("spacing", "Vehicle spacing center-to-center (m)", spacing);
    cmd.AddValue("out", "CSV trace output file path", traceOut);
    cmd.Parse(argc, argv);

    g_simTime = simTime;
    RngSeedManager::SetSeed(seed);
    RngSeedManager::SetRun(1);

    uint32_t totalNodes = kPlatoonN + nBg;
    NodeContainer nodes;
    nodes.Create(totalNodes);

    YansWifiChannelHelper channel;
    channel.SetPropagationDelay("ns3::ConstantSpeedPropagationDelayModel");
    // 5.9 GHz free-space reference loss at 1 m: ~47.86 dB
    channel.AddPropagationLoss("ns3::LogDistancePropagationLossModel",
                               "Exponent", DoubleValue(pathExp),
                               "ReferenceDistance", DoubleValue(1.0),
                               "ReferenceLoss", DoubleValue(47.86));
    channel.AddPropagationLoss("ns3::NakagamiPropagationLossModel",
                               "m0", DoubleValue(nakagamiM),
                               "m1", DoubleValue(nakagamiM),
                               "m2", DoubleValue(nakagamiM));

    YansWifiPhyHelper phy;
    phy.SetChannel(channel.Create());
    phy.Set("TxPowerStart", DoubleValue(txPowerDbm));
    phy.Set("TxPowerEnd", DoubleValue(txPowerDbm));

    WifiHelper wifi;
    wifi.SetStandard(WIFI_STANDARD_80211p);
    wifi.SetRemoteStationManager("ns3::ConstantRateWifiManager",
                                 "DataMode", StringValue("OfdmRate6MbpsBW10MHz"),
                                 "ControlMode", StringValue("OfdmRate6MbpsBW10MHz"),
                                 "NonUnicastMode", StringValue("OfdmRate6MbpsBW10MHz"));

    WifiMacHelper mac;
    mac.SetType("ns3::AdhocWifiMac", "QosSupported", BooleanValue(false));
    NetDeviceContainer devs = wifi.Install(phy, mac, nodes);

    MobilityHelper mob;
    mob.SetMobilityModel("ns3::ConstantVelocityMobilityModel");
    mob.Install(nodes);

    Ptr<UniformRandomVariable> bgLat = CreateObject<UniformRandomVariable>();
    bgLat->SetAttribute("Min", DoubleValue(-18.0));
    bgLat->SetAttribute("Max", DoubleValue(18.0));
    Ptr<UniformRandomVariable> bgLon = CreateObject<UniformRandomVariable>();
    bgLon->SetAttribute("Min", DoubleValue(-160.0));
    bgLon->SetAttribute("Max", DoubleValue(60.0));

    for (uint32_t i = 0; i < kPlatoonN; ++i) {
        Ptr<ConstantVelocityMobilityModel> m = nodes.Get(i)->GetObject<ConstantVelocityMobilityModel>();
        m->SetPosition(Vector(-static_cast<double>(i) * spacing, 0.0, 1.5));
        m->SetVelocity(Vector(speed, 0.0, 0.0));
    }
    for (uint32_t j = 0; j < nBg; ++j) {
        Ptr<ConstantVelocityMobilityModel> m = nodes.Get(kPlatoonN + j)->GetObject<ConstantVelocityMobilityModel>();
        double yLane = (bgLat->GetValue() >= 0.0 ? 3.5 : -3.5) + bgLat->GetValue() * 0.35;
        m->SetPosition(Vector(bgLon->GetValue(), yLane, 1.5));
        m->SetVelocity(Vector(speed, 0.0, 0.0));
    }

    InternetStackHelper inet;
    inet.Install(nodes);
    Ipv4AddressHelper ipv4;
    ipv4.SetBase("10.1.0.0", "255.255.0.0");
    ipv4.Assign(devs);

    g_jitterRv = CreateObject<UniformRandomVariable>();
    g_sendSocks.resize(kPlatoonN);
    g_seq.assign(kPlatoonN, 0);

    for (uint32_t i = 0; i < kPlatoonN; ++i) {
        Ptr<Socket> rx = Socket::CreateSocket(nodes.Get(i), UdpSocketFactory::GetTypeId());
        rx->Bind(InetSocketAddress(Ipv4Address::GetAny(), kPort));
        rx->SetAllowBroadcast(true);
        rx->SetRecvCallback([i](Ptr<Socket> s) { ReceiveBeacon(i, s); });

        Ptr<Socket> tx = Socket::CreateSocket(nodes.Get(i), UdpSocketFactory::GetTypeId());
        tx->SetAllowBroadcast(true);
        g_sendSocks[i] = tx;
    }

    // Schedule 10 Hz V2X beacons for platoon vehicles 0..6
    uint32_t nTicks = static_cast<uint32_t>(std::floor(simTime / 0.1));
    for (uint32_t i = 0; i < kPlatoonN - 1; ++i) {
        double phaseOffset = 0.004 * i;
        for (uint32_t k = 0; k < nTicks; ++k) {
            double tSched = k * 0.1 + phaseOffset + g_jitterRv->GetValue(0.0, 0.004);
            if (tSched < simTime - 0.05) {
                uint32_t seqIdx = k;
                Simulator::Schedule(Seconds(tSched), &SendPlatoonBeacon, i, seqIdx);
            }
        }
    }

    // Schedule competing 10 Hz V2X neighbors
    std::vector<Ptr<Socket>> bgSocks;
    for (uint32_t j = 0; j < nBg; ++j) {
        Ptr<Socket> s = Socket::CreateSocket(nodes.Get(kPlatoonN + j), UdpSocketFactory::GetTypeId());
        s->SetAllowBroadcast(true);
        bgSocks.push_back(s);
        double t0 = g_jitterRv->GetValue(0.001, 0.095);
        Simulator::Schedule(Seconds(t0), &SendBackgroundNoise, j, s);
    }

    Simulator::Stop(Seconds(simTime));
    Simulator::Run();
    Simulator::Destroy();

    // Aggregate per-link delivery & burst loss metrics
    uint64_t totalTx = 0;
    uint64_t totalRx = 0;
    std::vector<double> delaysMs;
    uint32_t globalMaxBurst = 0;

    std::ofstream fout;
    if (!traceOut.empty()) {
        fout.open(traceOut);
        fout << "src,dst,seq,tx_s,delivered,delay_s\n";
    }

    for (uint32_t src = 0; src < kPlatoonN - 1; ++src) {
        uint32_t dst = src + 1;
        uint32_t curBurst = 0;
        for (uint32_t seq = 0; seq < g_txTimes[src].size(); ++seq) {
            totalTx++;
            uint64_t k = MakeKey(dst, seq);
            auto it = g_rxMap.find(k);
            if (it != g_rxMap.end()) {
                totalRx++;
                curBurst = 0;
                double d = it->second.rxTime - it->second.txTime;
                delaysMs.push_back(d * 1000.0);
                if (fout.is_open()) {
                    fout << src << "," << dst << "," << seq << ","
                         << std::fixed << std::setprecision(6) << g_txTimes[src][seq]
                         << ",1," << d << "\n";
                }
            } else {
                curBurst++;
                if (curBurst > globalMaxBurst) globalMaxBurst = curBurst;
                if (fout.is_open()) {
                    fout << src << "," << dst << "," << seq << ","
                         << std::fixed << std::setprecision(6) << g_txTimes[src][seq]
                         << ",0,0.0\n";
                }
            }
        }
    }

    double pdr = totalTx ? static_cast<double>(totalRx) / totalTx : 0.0;
    double meanMs = 0.0, p95Ms = 0.0;
    if (!delaysMs.empty()) {
        for (double v : delaysMs) meanMs += v;
        meanMs /= delaysMs.size();
        std::sort(delaysMs.begin(), delaysMs.end());
        p95Ms = delaysMs[static_cast<size_t>(0.95 * (delaysMs.size() - 1))];
    }

    std::cout << std::fixed << std::setprecision(4)
              << "{\"seed\":" << seed
              << ",\"nbg\":" << nBg
              << ",\"exp\":" << pathExp
              << ",\"nakM\":" << nakagamiM
              << ",\"tx\":" << totalTx
              << ",\"rx\":" << totalRx
              << ",\"pdr\":" << pdr
              << ",\"drop_rate\":" << (1.0 - pdr)
              << ",\"mean_delay_ms\":" << meanMs
              << ",\"p95_delay_ms\":" << p95Ms
              << ",\"max_burst_drops\":" << globalMaxBurst
              << "}\n";
    return 0;
}
