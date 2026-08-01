import { Card, CardContent } from "@/components/ui/card";
import { RiskBadge } from "@/components/ui/badge";
import { familyLabel } from "@/lib/utils";

// Mirrors backend/ml/labels.py exactly (MALWARE_FAMILIES, FAMILY_BASE_RISK,
// MITRE_ATTACK_MAP) -- this is the engine's actual classification
// reference, not illustrative copy. If labels.py changes, update this to
// match.
const FAMILIES: {
  key: string;
  risk: "benign" | "low" | "medium" | "high" | "critical";
  description: string;
  mitre: { id: string; name: string }[];
}[] = [
  { key: "trojan", risk: "high", description: "Disguises itself as legitimate software while performing unauthorized actions once run.", mitre: [{ id: "T1204", name: "User Execution" }, { id: "T1055", name: "Process Injection" }] },
  { key: "virus", risk: "high", description: "Attaches to and modifies other files or programs so it spreads when they run.", mitre: [{ id: "T1204", name: "User Execution" }, { id: "T1546", name: "Event Triggered Execution" }] },
  { key: "worm", risk: "high", description: "Self-propagates across systems or removable media without needing a user to run it.", mitre: [{ id: "T1091", name: "Replication Through Removable Media" }, { id: "T1210", name: "Exploitation of Remote Services" }] },
  { key: "spyware", risk: "medium", description: "Covertly collects information about a system or its user's activity.", mitre: [{ id: "T1113", name: "Screen Capture" }, { id: "T1005", name: "Data from Local System" }] },
  { key: "rootkit", risk: "critical", description: "Hides its presence and other malicious activity by operating at a low level of the OS.", mitre: [{ id: "T1014", name: "Rootkit" }, { id: "T1547", name: "Boot or Logon Autostart Execution" }] },
  { key: "backdoor", risk: "critical", description: "Provides an attacker persistent, often covert, remote access to a system.", mitre: [{ id: "T1071", name: "Application Layer Protocol" }, { id: "T1547", name: "Boot or Logon Autostart Execution" }] },
  { key: "ransomware", risk: "critical", description: "Encrypts files or systems and demands payment for restoration.", mitre: [{ id: "T1486", name: "Data Encrypted for Impact" }, { id: "T1490", name: "Inhibit System Recovery" }] },
  { key: "downloader", risk: "medium", description: "A small first-stage payload whose main job is fetching further malicious code.", mitre: [{ id: "T1105", name: "Ingress Tool Transfer" }] },
  { key: "dropper", risk: "high", description: "Carries and installs a secondary payload, often obfuscated, onto the target system.", mitre: [{ id: "T1105", name: "Ingress Tool Transfer" }, { id: "T1027", name: "Obfuscated Files or Information" }] },
  { key: "loader", risk: "high", description: "A minimal stage-and-execute stub that decrypts or unpacks the real payload directly into memory.", mitre: [{ id: "T1620", name: "Reflective Code Loading" }, { id: "T1027", name: "Obfuscated Files or Information" }] },
  { key: "botnet", risk: "high", description: "Connects an infected host to a command-and-control network of similarly infected machines.", mitre: [{ id: "T1071", name: "Application Layer Protocol" }, { id: "T1059", name: "Command and Scripting Interpreter" }] },
  { key: "keylogger", risk: "high", description: "Records keystrokes to capture credentials and other sensitive input.", mitre: [{ id: "T1056.001", name: "Input Capture: Keylogging" }] },
  { key: "adware", risk: "low", description: "Displays unwanted advertising, often bundled with otherwise-legitimate software.", mitre: [{ id: "T1176", name: "Browser Extensions" }] },
  { key: "cryptominer", risk: "medium", description: "Uses the host's compute resources to mine cryptocurrency without consent.", mitre: [{ id: "T1496", name: "Resource Hijacking" }] },
  { key: "fileless_malware", risk: "high", description: "Runs as a script or directly in memory instead of shipping as its own standalone executable, leaving little on disk.", mitre: [{ id: "T1059.001", name: "Command and Scripting Interpreter: PowerShell" }, { id: "T1620", name: "Reflective Code Loading" }] },
];

export default function ThreatIntelligencePage() {
  return (
    <div className="space-y-4">
      <p className="max-w-2xl text-sm text-haze">
        The classifier scores every sample against these fifteen families plus benign. Base risk
        reflects the family alone — a scan&rsquo;s actual risk level can move up from confirmed YARA
        matches or down from low model confidence (see{" "}
        <code className="mono-tabular text-xs">app/services/risk_engine.py</code>).
      </p>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {FAMILIES.map((f) => (
          <Card key={f.key}>
            <CardContent className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="font-display text-sm font-semibold text-mist">{familyLabel(f.key)}</h3>
                <RiskBadge level={f.risk} size="sm" />
              </div>
              <p className="text-sm leading-relaxed text-haze">{f.description}</p>
              <div className="flex flex-wrap gap-1.5">
                {f.mitre.map((m) => (
                  <span
                    key={m.id}
                    title={m.name}
                    className="mono-tabular rounded-full bg-ultraviolet/10 px-2.5 py-1 text-[11px] font-medium text-ultraviolet-bright"
                  >
                    {m.id}
                  </span>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
