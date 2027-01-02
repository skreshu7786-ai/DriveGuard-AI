import { useEffect, useState } from "react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function MedicalCard({ accidentId }) {
  const { user } = useAuth();
  const [card, setCard] = useState(null);
  useEffect(() => {
    if (user?.role === "driver") return;
    api.get(`/api/safety/${accidentId}/medical-card`).then((r) => setCard(r.data)).catch(() => setCard(null));
  }, [accidentId, user?.role]);
  if (!card) return null;
  return (
    <div className="rounded-xl border border-red-500/40 p-4 text-sm">
      <h3 className="font-bold mb-1">Medical card</h3>
      <p>Blood group: {card.blood_group || "not recorded"}</p>
      <p>Medical notes: {card.medical_notes || "none recorded"}</p>
      {card.contacts.map((c, i) => <p key={i}>{c.name} ({c.relationship}): {c.phone}</p>)}
    </div>
  );
}
