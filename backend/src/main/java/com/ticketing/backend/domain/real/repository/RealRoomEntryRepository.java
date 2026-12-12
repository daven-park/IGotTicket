package com.ticketing.backend.domain.real.repository;

import com.ticketing.backend.domain.real.entity.RealRoomEntry;
import com.ticketing.backend.domain.real.entity.RealRoomEntryId;
import org.springframework.data.jpa.repository.JpaRepository;

public interface RealRoomEntryRepository extends JpaRepository<RealRoomEntry, RealRoomEntryId> {}
