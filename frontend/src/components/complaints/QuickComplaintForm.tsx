import { useEffect, useState, type FormEvent } from "react";
import { categoryOptions } from "../../lib/utils";

interface QuickComplaintFormProps {
  cityChoices: { city_id: string; state_id: string; label: string }[];
  onSubmit: (payload: {
    title: string;
    description: string;
    category: string;
    city_id: string;
    state_id: string;
    files: File[];
  }) => Promise<void>;
}

export default function QuickComplaintForm({ cityChoices, onSubmit }: QuickComplaintFormProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("auto");
  const [cityId, setCityId] = useState(cityChoices[0]?.city_id ?? "");
  const [files, setFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!cityId && cityChoices[0]) setCityId(cityChoices[0].city_id);
  }, [cityChoices, cityId]);

  const selectedCity = cityChoices.find((x) => x.city_id === cityId);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedCity) return;
    setSubmitting(true);
    try {
      await onSubmit({
        title,
        description,
        category,
        city_id: selectedCity.city_id,
        state_id: selectedCity.state_id,
        files,
      });
      setTitle("");
      setDescription("");
      setCategory("auto");
      setFiles([]);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="quick-form" onSubmit={submit}>
      <label>
        Title
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          minLength={10}
          required
        />
      </label>
      <label>
        Description
        <textarea
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          minLength={20}
          required
        />
      </label>
      <p className="ai-hint">AI will automatically suggest category.</p>
      <div className="quick-row">
        <label>
          Category
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            {categoryOptions.map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Location
          <select
            value={cityId}
            onChange={(e) => setCityId(e.target.value)}
            required
          >
            {cityChoices.map((choice) => (
              <option key={choice.city_id} value={choice.city_id}>
                {choice.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Upload Photo
          <input
            type="file"
            multiple
            accept="image/png,image/jpeg,image/webp"
            onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
          />
        </label>
      </div>
      <button className="primary-btn" disabled={submitting}>
        {submitting ? "Submitting..." : "Submit"}
      </button>
    </form>
  );
}
