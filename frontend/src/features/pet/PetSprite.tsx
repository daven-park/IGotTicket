import type { PetSpecies } from '../../types/pet';
import './pet.css';

export const petNames: Record<PetSpecies, string> = { CAT: '고양이', RABBIT: '토끼', SLIME: '슬라임' };

export default function PetSprite({ species, ribbon }: { species: PetSpecies; ribbon?: boolean }) {
  return (
    <span aria-hidden="true" className="pet-sprite" data-species={species}>
      <span className="pet-sprite-body" />
      {ribbon && <span className="pet-sprite-ribbon" data-decoration="RIBBON" />}
    </span>
  );
}
