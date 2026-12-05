import api from "./api";

function mapSupplier(supplier) {
  return {
    ...supplier,
    contactPerson: supplier.contact_person || "",
  };
}

function toPayload(form) {
  return {
    name: form.name.trim(),
    contact_person: form.contactPerson?.trim() || null,
    phone: form.phone?.trim() || null,
    email: form.email?.trim() || null,
    address: form.address?.trim() || null,
  };
}

export async function listSuppliers(params = {}) {
  const response = await api.get("/suppliers", {
    params: { page: 1, limit: 100, sort_by: "name", sort_order: "asc", ...params },
  });
  return {
    suppliers: response.data.items.map(mapSupplier),
    total: response.data.total,
  };
}

export async function createSupplier(form) {
  const response = await api.post("/suppliers", toPayload(form));
  return mapSupplier(response.data);
}

export async function updateSupplier(id, form) {
  const response = await api.patch(`/suppliers/${id}`, toPayload(form));
  return mapSupplier(response.data);
}

export async function setSupplierStatus(id, active) {
  const action = active ? "activate" : "deactivate";
  const response = await api.post(`/suppliers/${id}/${action}`);
  return mapSupplier(response.data);
}
